from __future__ import annotations

from app.services.hallucination_check import check_for_hallucinations


def test_clean_when_only_source_facts_appear() -> None:
    parsed = {
        "skills": ["Python", "AWS"],
        "experience": [{"company": "Acme Corp", "start_date": "2020", "end_date": "2024"}],
    }
    rendered = "Worked at Acme Corp from 2020 to 2024. Skilled in Python and AWS."
    report = check_for_hallucinations(rendered, parsed)
    assert report.is_clean
    assert report.findings == []


def test_invented_year_is_flagged() -> None:
    parsed = {"experience": [{"company": "Acme Corp", "start_date": "2020", "end_date": "2024"}]}
    rendered = "Worked at Acme Corp from 2020 to 2024. Founded company in 2010."
    report = check_for_hallucinations(rendered, parsed)
    assert not report.is_clean
    assert any(f.category == "year" and f.value == "2010" for f in report.findings)


def test_invented_company_name_is_flagged() -> None:
    parsed = {"experience": [{"company": "Acme Corp", "start_date": "2020", "end_date": "2024"}]}
    rendered = "Worked at Acme Corp and also at Globex Industries during the same period."
    report = check_for_hallucinations(rendered, parsed)
    assert any(f.category == "proper_noun" and "Globex" in f.value for f in report.findings)


def test_section_labels_not_flagged() -> None:
    parsed = {"skills": ["Python"]}
    rendered = "Professional Summary\nPython developer.\nTechnical Skills\nPython"
    report = check_for_hallucinations(rendered, parsed)
    # The section labels are common stoplist items, should not produce findings.
    assert not any(f.category == "proper_noun" and "Summary" in f.value for f in report.findings)


def test_number_unit_hallucination_flagged() -> None:
    parsed = {"experience": [{"company": "Acme", "bullets": ["Worked 5 years there."]}]}
    rendered = "10 years at Acme. Increased efficiency by 87%."
    report = check_for_hallucinations(rendered, parsed)
    assert any(f.category == "number_unit" and "10 years" in f.value for f in report.findings)
    assert any(f.category == "number_unit" and "87%" in f.value for f in report.findings)
