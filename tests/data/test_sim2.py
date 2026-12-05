from farmanach.data.sim2 import file_url, insert_statement


def test_insert_statement_maps_columns():
    url = file_url(2024)
    sql = insert_statement(url)
    assert url in sql
    assert "toUInt32(LAMBX) * 100000 + toUInt32(LAMBY)" in sql
    assert "makeDate(intDiv(DATE, 10000), intDiv(DATE, 100) % 100, DATE % 100)" in sql  # parseDateTime fails before 1971
    assert "format_csv_delimiter = ';'" in sql
    assert sql.startswith("INSERT INTO farmanach.sim2_daily")


def test_file_url_pattern():
    assert file_url(2024).endswith("/REF_CC/SIM/QUOT_SIM2_2024.csv.gz")
    assert file_url("latest").endswith("QUOT_SIM2_latest.csv.gz")


def test_latest_filter_wraps_the_source():
    sql = insert_statement(file_url("latest"), where="date > toDate('2026-12-01')")
    assert "WHERE date > toDate('2026-12-01')" in sql
    assert sql.index("url(") < sql.index("WHERE date")


def test_one_column_per_schema_column():
    import re
    from pathlib import Path

    from farmanach.data.sim2 import SELECT_COLUMNS

    schema = (Path(__file__).parents[2] / "sql" / "001_schema.sql").read_text()
    block = re.search(r"sim2_daily \((.*?)\) ENGINE", schema, re.S).group(1)
    columns = [part for part in block.split(",") if part.strip()]
    top_level = re.sub(r"\([^()]*\)", "", re.sub(r"\([^()]*\)", "", SELECT_COLUMNS))
    assert top_level.count(",") + 1 == len(columns)
