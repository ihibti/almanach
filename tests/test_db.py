from farmanach.db import qualified, statements


def test_qualified_adds_database():
    assert qualified("forecasts", "farmanach") == "farmanach.forecasts"


def test_qualified_keeps_explicit_database():
    assert qualified("system.tables", "farmanach") == "system.tables"


def test_statements_splits_and_drops_blanks():
    text = "CREATE DATABASE a;\n\nCREATE TABLE a.t (x UInt8)\nENGINE = Memory;\n  \n"
    assert statements(text) == ["CREATE DATABASE a", "CREATE TABLE a.t (x UInt8)\nENGINE = Memory"]


def test_as_utc_marks_naive_datetimes_and_leaves_the_rest():
    from datetime import datetime, timezone

    from farmanach.db import as_utc

    assert as_utc(datetime(2026, 12, 5, 13, 0)) == datetime(2026, 12, 5, 13, 0, tzinfo=timezone.utc)
    aware = datetime(2026, 12, 5, 13, 0, tzinfo=timezone.utc)
    assert as_utc(aware) is aware
    assert as_utc("open") == "open" and as_utc(None) is None
