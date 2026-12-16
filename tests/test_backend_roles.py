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


def test_ensure_sheet_adds_tabs(tmp_path, monkeypatch):
    path = tmp_path / "Internships.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Software Developer"
    ws.append(common.HEAD)
    ws.append(["1", "Acme", "Intern"])
    wb.save(path)
    roles = {"Software Developer": {}, "Marketing": {}}
    monkeypatch.setitem(common.CFG, "sheet", str(path))
    monkeypatch.setitem(common.CFG, "roles", roles)
    common.ensure_sheet()
    wb = load_workbook(path)
    assert wb.sheetnames == ["Software Developer", "Marketing"]
    assert [c.value for c in wb["Marketing"][1]] == common.HEAD
    assert wb["Software Developer"].cell(2, 2).value == "Acme"


def test_ensure_sheet_creates_workbook(tmp_path, monkeypatch):
    path = tmp_path / "new" / "Internships.xlsx"
    monkeypatch.setitem(common.CFG, "sheet", str(path))
    monkeypatch.setitem(common.CFG, "roles", {"Design": {}, "Finance": {}})
    common.ensure_sheet()
    assert load_workbook(path).sheetnames == ["Design", "Finance"]
