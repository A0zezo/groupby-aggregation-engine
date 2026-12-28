import pytest

from gblite import Table

ROWS = [
    {"region": "north", "month": "jan", "amount": 10.0, "rep": "sara"},
    {"region": "north", "month": "jan", "amount": 20.0, "rep": "omar"},
    {"region": "north", "month": "feb", "amount": 30.0, "rep": "sara"},
    {"region": "south", "month": "jan", "amount": 5.0, "rep": "hala"},
    {"region": "south", "month": "feb", "amount": 15.0, "rep": "hala"},
    {"region": "south", "month": "feb", "amount": None, "rep": "omar"},
]


def test_single_key_aggregation():
    result = Table(ROWS).group_by("region").aggregate(
        {"amount": ["sum", "mean", "min", "max", "count"], "rep": ["nunique"]}
    )
    assert [row["region"] for row in result] == ["north", "south"]
    north, south = result
    assert north["amount_sum"] == 60.0
    assert north["amount_mean"] == 20.0
    assert north["amount_count"] == 3
    assert north["rep_nunique"] == 2
    assert south["amount_sum"] == 20.0
    assert south["amount_count"] == 2          # the None is skipped
    assert south["rep_nunique"] == 2


def test_two_keys_and_ordering():
    result = Table(ROWS).group_by("region", "month").aggregate({"amount": ["sum"]})
    keys = [(row["region"], row["month"]) for row in result]
    assert keys == [("north", "feb"), ("north", "jan"), ("south", "feb"), ("south", "jan")]
    assert result[0]["amount_sum"] == 30.0
    assert result[1]["amount_sum"] == 30.0


def test_median_and_stdev():
    table = Table([{"g": "a", "v": 1}, {"g": "a", "v": 3}, {"g": "a", "v": 8}, {"g": "a", "v": 10}])
    result = table.group_by("g").aggregate({"v": ["median", "stdev", "mean"]})[0]
    assert result["v_median"] == pytest.approx(5.5)
    assert result["v_mean"] == pytest.approx(5.5)
    assert result["v_stdev"] == pytest.approx(4.2032, abs=1e-4)   # sample sd: sqrt(53/3)


def test_row_count_and_no_keys():
    table = Table(ROWS)
    result = table.aggregate({"*": ["count"], "amount": ["sum"]})
    assert len(result) == 1
    assert result[0]["count"] == 6
    assert result[0]["amount_sum"] == 80.0


def test_first_and_last():
    result = Table(ROWS).group_by("region").aggregate({"rep": ["first", "last"]})
    assert result[0]["rep_first"] == "sara"
    assert result[0]["rep_last"] == "sara"


def test_empty_table():
    assert Table([]).aggregate({"*": ["count"]}) == []
    with pytest.raises(KeyError):
        Table([]).group_by("x")        # no rows means no known columns


def test_validation():
    table = Table(ROWS)
    with pytest.raises(KeyError):
        table.group_by("country")
    with pytest.raises(ValueError):
        table.group_by()
    with pytest.raises(ValueError):
        table.aggregate({})
    with pytest.raises(ValueError):
        table.aggregate({"amount": ["mode"]})
    with pytest.raises(KeyError):
        table.aggregate({"missing": ["sum"]})
    with pytest.raises(ValueError):
        table.aggregate({"*": ["sum"]})
    with pytest.raises(ValueError):
        Table([{"g": "a", "v": "text"}]).aggregate({"v": ["sum"]})
