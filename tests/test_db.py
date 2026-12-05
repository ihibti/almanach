from farmanach.db import qualified, statements


def test_qualified_adds_database():
    assert qualified("forecasts", "farmanach") == "farmanach.forecasts"


def test_qualified_keeps_explicit_database():
    assert qualified("system.tables", "farmanach") == "system.tables"


def test_statements_splits_and_drops_blanks():
    text = "CREATE DATABASE a;\n\nCREATE TABLE a.t (x UInt8)\nENGINE = Memory;\n  \n"
    assert statements(text) == ["CREATE DATABASE a", "CREATE TABLE a.t (x UInt8)\nENGINE = Memory"]
