from __future__ import annotations

from datetime import datetime

from app.services.filename_renderer import render_filename

WHEN = datetime(2026, 6, 5)


def test_basic_pattern_substitution() -> None:
    name = render_filename(
        "{FirstName}{LastName}_{ClientName}_{YYYYMMDD}",
        employee_name="John Smith",
        client_name="Acme Corp",
        when=WHEN,
        extension="docx",
    )
    assert name == "JohnSmith_AcmeCorp_20260605.docx"


def test_collision_appends_suffix() -> None:
    taken: set[str] = set()
    a = render_filename(
        "{FirstName}{LastName}_{ClientName}_{YYYYMMDD}",
        employee_name="John Smith",
        client_name="Acme",
        when=WHEN,
        extension="docx",
        taken=taken,
    )
    taken.add(a)
    b = render_filename(
        "{FirstName}{LastName}_{ClientName}_{YYYYMMDD}",
        employee_name="John Smith",
        client_name="Acme",
        when=WHEN,
        extension="docx",
        taken=taken,
    )
    taken.add(b)
    c = render_filename(
        "{FirstName}{LastName}_{ClientName}_{YYYYMMDD}",
        employee_name="John Smith",
        client_name="Acme",
        when=WHEN,
        extension="docx",
        taken=taken,
    )
    assert a == "JohnSmith_Acme_20260605.docx"
    assert b == "JohnSmith_Acme_20260605-2.docx"
    assert c == "JohnSmith_Acme_20260605-3.docx"


def test_illegal_chars_stripped() -> None:
    name = render_filename(
        "{FirstName}{LastName}_{ClientName}",
        employee_name='John "Q" Smith*',
        client_name="A/Cme:Corp",
        when=WHEN,
        extension="docx",
    )
    assert "<" not in name
    assert ">" not in name
    assert ":" not in name
    assert "/" not in name
    assert "\\" not in name
    assert "|" not in name
    assert "?" not in name
    assert "*" not in name
    assert '"' not in name


def test_single_name_handled() -> None:
    name = render_filename(
        "{FirstName}{LastName}_{ClientName}_{YYYYMMDD}",
        employee_name="Cher",
        client_name="Acme",
        when=WHEN,
        extension="docx",
    )
    assert name.startswith("Cher")
    assert name.endswith("_Acme_20260605.docx")


def test_max_length_enforced() -> None:
    very_long = "X" * 500
    name = render_filename(
        "{FirstName}{LastName}",
        employee_name=very_long + " Smith",
        client_name="A",
        when=WHEN,
        extension="docx",
    )
    assert len(name) <= 200
