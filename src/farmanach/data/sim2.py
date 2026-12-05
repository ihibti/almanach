"""Météo-France SIM2 daily soil-water history, loaded server-side through ClickHouse url()."""

from __future__ import annotations

from farmanach.db import client

BASE_URL = "https://meteofrance.s3.sbg.io.cloud.ovh.net/data/REF_CC/SIM/QUOT_SIM2_{name}.csv.gz"
TABLE = "farmanach.sim2_daily"

SELECT_COLUMNS = (
    "toUInt32(LAMBX) * 100000 + toUInt32(LAMBY) AS cell_id, "
    "makeDate(intDiv(DATE, 10000), intDiv(DATE, 100) % 100, DATE % 100) AS date, "
    "PRENEI, PRELIQ, T, FF, Q, DLI, SSI, HU, EVAP, ETP, PE, SWI, SSWI_10J, DRAINC, RUNC, "
    "RESR_NEIGE, RESR_NEIGE6, HTEURNEIGE, HTEURNEIGE6, HTEURNEIGEX, SNOW_FRAC, ECOULEMENT, "
    "WG_RACINE, WGI_RACINE, TINF_H, TSUP_H"
)


def file_url(name: int | str) -> str:
    return BASE_URL.format(name=name)


def insert_statement(url: str, where: str = "") -> str:
    """One INSERT for one source file. `where` filters on the output columns (cell_id, date)."""
    source = f"SELECT {SELECT_COLUMNS} FROM url('{url}', 'CSVWithNames') SETTINGS format_csv_delimiter = ';'"
    if not where:
        return f"INSERT INTO {TABLE} {source}"
    return f"INSERT INTO {TABLE} SELECT * FROM ({source}) WHERE {where}"


def _count(where: str) -> int:
    return int(client().command(f"SELECT count() FROM {TABLE} WHERE {where}"))


def load_year(year: int) -> int:
    """Idempotent: drops the year's partition, then loads the yearly file. Returns rows inserted."""
    client().command(f"ALTER TABLE {TABLE} DROP PARTITION {year}")
    client().command(insert_statement(file_url(year)), settings={"max_execution_time": 1800})
    return _count(f"toYear(date) = {year}")


def load_years(first: int, last: int) -> int:
    """One statement per year, so a failure costs one year."""
    return sum(load_year(year) for year in range(first, last + 1))


def load_latest() -> int:
    """Appends the days of QUOT_SIM2_latest that are newer than what the table holds."""
    latest = client().command(f"SELECT max(date) FROM {TABLE}")
    before = _count("1")
    client().command(insert_statement(file_url("latest"), where=f"date > toDate('{latest}')"))
    return _count("1") - before
