import copy
import json
import pathlib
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
    assert sc.rx_from_words(["c++", "full.?stack"], {"full.?stack"}) == r"c\+\+|full.?stack"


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
    assert m["relevant"] == m["title_rule"] == "marketing|seo"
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
