import copy
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import setup_cfg as sc  # noqa: E402


def example():
    return json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))


def test_parse_slugs_roundtrip():
    slugs = ["data-analytics-internship-in-bangalore", "work-from-home-data-analytics-internships", "role/r/x"]
    p = sc.parse_slugs(slugs)
    assert p == {"categories": ["data-analytics"], "cities": ["bangalore"], "remote": True, "extra": ["role/r/x"]}
    assert sc.build_slugs(["data-analytics"], ["bengaluru"], True, ["role/r/x"]) == slugs


def test_words_and_regex():
    assert sc.words_from_rx("full.?stack|(?<!quality )analy|web dev") == ["full.?stack", "(?<!quality )analy", "web dev"]
    assert sc.words_from_rx(None) == []
    assert sc.rx_from_words(["c++ dev", "full.?stack"], {"full.?stack": "full.?stack"}) == r"c\+\+ dev|full.?stack"


def test_view_of_jitvan_config():
    cfg = example()
    v = sc.setup_view(cfg, False)
    assert [r["name"] for r in v["roles"]] == list(cfg["roles"])
    assert v["cities"] == ["Bangalore"]
    assert v["remote"] is True
    assert v["min_stipend"] == 10000
    swe = v["roles"][0]
    assert swe["title_words"] == sc.words_from_rx(cfg["roles"]["Software Developer"]["title_rule"])
    assert v["presets"] and all({"name", "categories", "title_words", "skills"} <= set(p) for p in v["presets"])


def test_apply_unchanged_view_keeps_config():
    cfg = example()
    new = sc.apply_setup(copy.deepcopy(cfg), sc.setup_view(cfg, False))
    for name, rc in cfg["roles"].items():
        for k in ("relevant", "title_rule", "exclude", "internshala", "wellfound", "skills"):
            assert new["roles"][name].get(k) == rc.get(k), (name, k)
    assert new["classify_order"] == cfg["classify_order"]
    assert set(cfg["locations"]) <= set(new["locations"])


def test_apply_new_role():
    cfg = example()
    v = sc.setup_view(cfg, False)
    v["cities"], v["remote"] = ["Pune"], False
    v["roles"].append({"name": "Marketing", "categories": ["marketing", "digital-marketing"],
                       "title_words": ["marketing", "seo"], "skills": ["seo"]})
    new = sc.apply_setup(cfg, v)
    m = new["roles"]["Marketing"]
    assert m["internshala"] == ["marketing-internship-in-pune", "digital-marketing-internship-in-pune"]
    assert m["relevant"] == m["title_rule"] == r"marketing|(?<![a-z0-9])seo(?![a-z0-9])"
    assert m["wellfound"] == []
    assert new["classify_order"][-1] == "Marketing"
    assert "pune" in new["locations"] and "remote" not in new["locations"]
    assert new["resumes"]["Marketing"] == "resumes/Marketing.pdf"


@pytest.mark.parametrize("mutate", [
    lambda v: v.update(roles=[]),
    lambda v: v["roles"].extend([{"name": "Design"}, {"name": "design"}]),
    lambda v: v["roles"].append({"name": "A/B"}),
    lambda v: v["roles"].append({"name": "x" * 32}),
    lambda v: v.update(min_stipend=-1),
    lambda v: v.update(cities=[], remote=False),
])
def test_apply_rejects(mutate):
    cfg = example()
    v = sc.setup_view(cfg, False)
    mutate(v)
    with pytest.raises(ValueError):
        sc.apply_setup(cfg, v)


def test_city_spellings():
    cfg = example()
    v = sc.setup_view(cfg, False)
    v["cities"] = ["Gurugram"]
    new = sc.apply_setup(cfg, v)
    assert {"gurugram", "gurgaon"} <= set(new["locations"])
    assert "data-analytics-internship-in-gurgaon" in new["roles"]["Data Analyst"]["internshala"]


def test_shortcuts():
    s = sc.shortcuts(["Software Developer", "Data Analyst", "Cybersecurity"])
    assert s["swe"] == "Software Developer" and s["da"] == "Data Analyst" and s["cyb"] == "Cybersecurity"
    p = sc.shortcuts(["Product Design"])
    assert p["pd"] == "Product Design" and p["product"] == "Product Design" and p["product design"] == "Product Design"


def test_short_words_match_whole_words_only():
    rx = sc.rx_from_words(["ml", "ai", "c++", "machine learning"], {})
    for title in ["HTML Developer", "Email Marketing", "Sales Trainee"]:
        assert not re.search(rx, title, re.I), title
    for title in ["ML Intern", "AI/ML intern", "C++ Developer", "Machine Learning Intern"]:
        assert re.search(rx, title, re.I), title
    assert [sc.display_word(p) for p in sc.words_from_rx(rx)] == ["ml", "ai", "c++", "machine learning"]
    assert sc.display_word(r"\bweb\b") == r"\bweb\b"
    assert sc.display_word("full.?stack") == "full.?stack"


def test_typed_words_show_plain_and_survive_unchanged_save():
    cfg = example()
    v = sc.setup_view(cfg, False)
    v["roles"].append({"name": "Systems", "categories": ["embedded-systems"], "title_words": ["c++", "ml", ".net"], "skills": []})
    cfg2 = sc.apply_setup(cfg, v)
    v2 = sc.setup_view(cfg2, False)
    assert v2["roles"][-1]["title_words"] == ["c++", "ml", ".net"]
    cfg3 = sc.apply_setup(copy.deepcopy(cfg2), v2)
    assert cfg3["roles"]["Systems"]["relevant"] == cfg2["roles"]["Systems"]["relevant"]
    v2["roles"][-1]["title_words"].append("rust")  # editing keeps the earlier pieces as they were
    cfg4 = sc.apply_setup(copy.deepcopy(cfg2), v2)
    assert cfg4["roles"]["Systems"]["relevant"].startswith(cfg2["roles"]["Systems"]["relevant"] + "|")


def test_odd_slugs_are_kept_as_extra():
    odd = ["data-science-internship-in-bangalore/stipend-10000", "x-internship-in-bangalore,mumbai"]
    assert sc.parse_slugs(odd) == {"categories": [], "cities": [], "remote": False, "extra": odd}
    cfg = example()
    cfg["roles"]["Data Analyst"]["internshala"] += odd
    new = sc.apply_setup(copy.deepcopy(cfg), sc.setup_view(cfg, False))
    assert new["roles"]["Data Analyst"]["internshala"] == cfg["roles"]["Data Analyst"]["internshala"]


def test_save_marks_setup_done():
    cfg = example()
    assert sc.apply_setup(cfg, sc.setup_view(cfg, False))["setup_done"] is True


def test_setup_round_trips_recruiter_auto():
    cfg = example()
    view = sc.setup_view(cfg, False)
    assert view["recruiter_auto"] is True
    new = sc.apply_setup(cfg, {**view, "recruiter_auto": False})
    assert new["recruiter_email"]["auto_on_apply"] is False
    assert sc.setup_view(new, False)["recruiter_auto"] is False
    kept = sc.apply_setup(new, {k: v for k, v in sc.setup_view(new, False).items() if k != "recruiter_auto"})
    assert kept["recruiter_email"]["auto_on_apply"] is False       # leaving the field out keeps the old value
