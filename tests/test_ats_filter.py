import ats


def _row(title, location="Bengaluru", commitment=""):
    return {"title": title, "location": location, "commitment": commitment, "url": "u", "stipend": "", "id": "1"}


def test_internal_and_international_are_not_internships():
    rows = [_row("Internal Audit Manager"), _row("Senior Product Manager - International", "Remote - India"),
            _row("Engineering Manager - Internal Systems"), _row("Security Engineer Intern"),
            _row("Software Engineering Internship"), _row("Summer Interns - Data"),
            _row("Data Analyst", commitment="Intern")]
    got = [r["title"] for r in ats.internships("greenhouse", "x", rows)]
    assert got == ["Security Engineer Intern", "Software Engineering Internship", "Summer Interns - Data", "Data Analyst"]


def test_refresh_board_jobs_uses_the_same_filter():
    import refresh
    refresh._BOARDS[("greenhouse", "t")] = [_row("Internal Audit Manager"), _row("Security Engineer Intern")]
    got = [j["title"] for j in refresh.board_jobs({"ats": "greenhouse", "board": "t"})]
    assert got == ["Security Engineer Intern"]
