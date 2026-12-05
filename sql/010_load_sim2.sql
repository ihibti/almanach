-- Stream A, task A1: load one SIM2 yearly file server-side (here 2025). Used by farmanach.data.sim2.
-- Idempotent per year on the MergeTree from sql/011: drop the partition, then insert.
-- Not applied by init-db; run by hand or through farmanach.data.sim2.load_years().
ALTER TABLE farmanach.sim2_daily DROP PARTITION 2025;
INSERT INTO farmanach.sim2_daily
SELECT toUInt32(LAMBX) * 100000 + toUInt32(LAMBY) AS cell_id, makeDate(intDiv(DATE, 10000), intDiv(DATE, 100) % 100, DATE % 100) AS date,
       PRENEI, PRELIQ, T, FF, Q, DLI, SSI, HU, EVAP, ETP, PE, SWI, SSWI_10J, DRAINC, RUNC,
       RESR_NEIGE, RESR_NEIGE6, HTEURNEIGE, HTEURNEIGE6, HTEURNEIGEX, SNOW_FRAC, ECOULEMENT,
       WG_RACINE, WGI_RACINE, TINF_H, TSUP_H
FROM url('https://meteofrance.s3.sbg.io.cloud.ovh.net/data/REF_CC/SIM/QUOT_SIM2_2025.csv.gz', 'CSVWithNames')
SETTINGS format_csv_delimiter = ';';
