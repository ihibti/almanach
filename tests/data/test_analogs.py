from farmanach.data.analogs import statement


def test_distance_sql_names_both_terms():
    sql = statement()
    assert "abs(h.swi - n.swi_now) + abs(h.d7 - n.d7_now)" in sql
    assert "lagInFrame(swi, 7)" in sql


def test_statement_is_parameterised_and_bounded():
    sql = statement()
    for name in ("{cutoff:Date}", "{k:UInt16}", "{trigger:Float32}", "{window:UInt16}"):
        assert name in sql
    assert "LIMIT {k:UInt16} BY cell_id" in sql
    assert "toYear(date) < toYear(c)" in sql
    assert not sql.endswith(";")


def test_trigger_days_are_null_when_not_reached():
    sql = statement()
    assert "ROWS BETWEEN 1 FOLLOWING AND 30 FOLLOWING" in sql
    assert "if(best.2 = 0, NULL" in sql
