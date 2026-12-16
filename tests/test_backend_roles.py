import pathlib
import sys

from openpyxl import Workbook, load_workbook

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import common  # noqa: E402
import refresh  # noqa: E402


def test_off_topic_respects_role():
    mkt = refresh.off_topic_for("marketing|seo")
    assert not mkt.search("Marketing Intern")
    assert mkt.search("Sales Intern")
    assert refresh.off_topic_for("software|developer").search("Marketing Intern")
    hr = refresh.off_topic_for(r"hr|human resource|recruit")
    assert not hr.search("HR Intern") and not hr.search("Talent Recruitment Intern")


def test_off_topic_uses_title_words_not_samples():
    assert refresh.off_topic_for("data|analy").search("Data Entry Intern")
    assert refresh.off_topic_for("security|soc").search("Social Media Intern")
    assert refresh.off_topic_for("(?<![a-z0-9])ui(?![a-z0-9])|ux").search("Recruitment Intern")


def _wb_with(path, tabs):
    wb = Workbook()
    wb.active.title = tabs[0]
    for t in tabs[1:]:
        wb.create_sheet(t)
    for t in tabs:
        wb[t].append(common.HEAD)
    wb[tabs[0]].append(["1", "Acme", "Intern"])
    wb.save(path)


def test_tab_finds_any_case_and_creates_missing(tmp_path):
    path = tmp_path / "Internships.xlsx"
    _wb_with(path, ["Data Analyst"])
    wb = load_workbook(path)
    assert common.tab(wb, "data analyst").title == "Data Analyst"
    assert wb.sheetnames == ["Data Analyst"]
    ws = common.tab(wb, "Marketing")
    assert wb.sheetnames == ["Data Analyst", "Marketing"]
    assert [c.value for c in ws[1]] == common.HEAD


def test_ensure_sheet_leaves_existing_workbook(tmp_path, monkeypatch):
    path = tmp_path / "Internships.xlsx"
    _wb_with(path, ["Software Developer"])
    before = path.stat().st_mtime_ns
    monkeypatch.setitem(common.CFG, "sheet", str(path))
    monkeypatch.setitem(common.CFG, "roles", {"Software Developer": {}, "Marketing": {}})
    common.ensure_sheet()
    assert path.stat().st_mtime_ns == before
    assert load_workbook(path).sheetnames == ["Software Developer"]


def test_classify_skips_role_where_title_is_off_topic(monkeypatch):
    monkeypatch.setitem(common.CFG, "roles", {
        "Data Analyst": {"title_rule": "analy", "relevant": "data|analy", "skills": []},
        "Marketing": {"title_rule": "marketing", "relevant": "marketing", "skills": []}})
    monkeypatch.setitem(common.CFG, "classify_order", ["Data Analyst", "Marketing"])
    assert common.classify("Marketing Analyst") == "Marketing"
    assert common.classify("Data Analyst Intern") == "Data Analyst"


def test_ensure_sheet_creates_workbook(tmp_path, monkeypatch):
    path = tmp_path / "new" / "Internships.xlsx"
    monkeypatch.setitem(common.CFG, "sheet", str(path))
    monkeypatch.setitem(common.CFG, "roles", {"Design": {}, "Finance": {}})
    common.ensure_sheet()
    assert load_workbook(path).sheetnames == ["Design", "Finance"]
