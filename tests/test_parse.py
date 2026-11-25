import pytest

from specmismatch.parse import (
    parse_beam_id, parse_dimension_pair, parse_number, parse_revision, parse_unit,
)


def test_dimension_pair():
    assert parse_dimension_pair("230 x 450") == (230.0, 450.0)
    assert parse_dimension_pair("0.23x0.45") == (0.23, 0.45)
    assert parse_dimension_pair("230 X 450 ") == (230.0, 450.0)
    assert parse_dimension_pair("230 450") is None  # missing separator is not guessed
    assert parse_dimension_pair("2?0 x 450") is None
    assert parse_dimension_pair("") is None


def test_number_and_revision():
    assert parse_number(" 450 ") == 450.0 and parse_number("4 50") is None
    assert parse_revision("R2") == "R2" and parse_revision("r 12") == "R12"
    assert parse_revision("RZ") is None and parse_revision("2") is None


@pytest.mark.parametrize("text,unit", [("DIMENSIONS IN mm", "mm"), ("Width (m)", "m"),
                                       ("Depth (mm)", "mm"), ("Span (xx)", None), ("hello", None)])
def test_unit(text, unit):
    assert parse_unit(text) == unit


def test_beam_id_raw():
    assert parse_beam_id(" b-12 ") == "b-12" and parse_beam_id("  ") is None
