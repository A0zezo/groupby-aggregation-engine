"""A single-pass group-by over rows of dicts, with the aggregations spelled out.

Every aggregation keeps only the state it needs: sum and mean track a total and a count, min and max keep
one value, median collects the values, nunique a set. One pass over the rows fills every group at once, so
grouping by two keys costs the same scan as grouping by one. Missing values (None) are skipped by every
aggregation except the row count, which is what a data analyst expects and what pandas does with
`skipna=True`.
"""
from __future__ import annotations

AGGREGATIONS = ("count", "sum", "mean", "min", "max", "median", "stdev", "nunique", "first", "last")
_NUMERIC = ("sum", "mean", "min", "max", "median", "stdev")


class _Accumulator:
    __slots__ = ("aggregation", "count", "total", "total_sq", "values", "distinct", "low", "high", "edge")

    def __init__(self, aggregation: str):
        self.aggregation = aggregation
        self.count = 0
        self.total = 0.0
        self.total_sq = 0.0
        self.values = []
        self.distinct = set()
        self.low = None
        self.high = None
        self.edge = None

    def add(self, value):
        if self.aggregation == "count":
            if value is not None:
                self.count += 1
            return
        if value is None:
            return
        if self.aggregation in _NUMERIC:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                try:
                    value = float(value)
                except (TypeError, ValueError):
                    raise ValueError(f"{self.aggregation} needs numbers, got {value!r}") from None
            value = float(value)
            self.count += 1
            self.total += value
            self.total_sq += value * value
            self.low = value if self.low is None or value < self.low else self.low
            self.high = value if self.high is None or value > self.high else self.high
            if self.aggregation == "median":
                self.values.append(value)
            return
        if self.aggregation == "nunique":
            self.distinct.add(value)
            return
        if self.aggregation == "first":
            if self.edge is None:
                self.edge = value
            return
        if self.aggregation == "last":
            self.edge = value
            return
        raise ValueError(f"unknown aggregation {self.aggregation!r}")

    def result(self):
        if self.aggregation == "count":
            return self.count
        if self.count == 0 and self.aggregation in _NUMERIC:
            return None
        if self.aggregation == "sum":
            return self.total
        if self.aggregation == "mean":
            return self.total / self.count
        if self.aggregation == "min":
            return self.low
        if self.aggregation == "max":
            return self.high
        if self.aggregation == "median":
            ordered = sorted(self.values)
            middle = len(ordered) // 2
            if len(ordered) % 2:
                return ordered[middle]
            return (ordered[middle - 1] + ordered[middle]) / 2
        if self.aggregation == "stdev":
            if self.count < 2:
                return None
            variance = (self.total_sq - self.total * self.total / self.count) / (self.count - 1)
            return variance ** 0.5
        if self.aggregation == "nunique":
            return len(self.distinct)
        if self.aggregation in ("first", "last"):
            return self.edge
        raise ValueError(f"unknown aggregation {self.aggregation!r}")


class Table:
    def __init__(self, rows):
        self.rows = [dict(row) for row in rows]
        self.columns = set()
        for row in self.rows:
            self.columns.update(row)

    def group_by(self, *keys):
        if not keys:
            raise ValueError("group_by needs at least one column")
        missing = [key for key in keys if key not in self.columns]
        if missing:
            raise KeyError(f"no such column: {', '.join(missing)}")
        return _Grouped(self.rows, keys)

    def aggregate(self, spec):
        return _Grouped(self.rows, ()).aggregate(spec)


class _Grouped:
    def __init__(self, rows, keys):
        self.rows = rows
        self.keys = keys

    def _validate(self, spec):
        if not spec:
            raise ValueError("aggregation spec is empty")
        plan = []
        for column, aggregations in spec.items():
            if isinstance(aggregations, str):
                aggregations = [aggregations]
            for aggregation in aggregations:
                if aggregation not in AGGREGATIONS:
                    raise ValueError(f"unknown aggregation {aggregation!r}")
                if column == "*":
                    if aggregation not in ("count", "nunique"):
                        raise ValueError("the '*' column only supports count and nunique")
                    plan.append(("*", aggregation))
                    continue
                if column not in (self.rows[0] if self.rows else {}):
                    raise KeyError(f"no such column: {column}")
                plan.append((column, aggregation))
        return plan

    def aggregate(self, spec):
        plan = self._validate(spec)
        groups = {}
        for row in self.rows:
            key = tuple(row.get(column) for column in self.keys)
            state = groups.get(key)
            if state is None:
                state = groups[key] = [_Accumulator(aggregation) for _, aggregation in plan]
                if not self.keys:
                    state_counts = 0
            for (column, _), accumulator in zip(plan, state):
                if column == "*":
                    accumulator.add(1 if accumulator.aggregation == "count" else tuple(sorted(row.items())))
                else:
                    accumulator.add(row.get(column))
        output = []
        for key in sorted(groups, key=lambda item: tuple((value is None, value) for value in item)):
            record = dict(zip(self.keys, key))
            for (column, aggregation), accumulator in zip(plan, groups[key]):
                name = "count" if column == "*" and aggregation == "count" else f"{column}_{aggregation}" if column != "*" else f"nunique"
                record[name] = accumulator.result()
            output.append(record)
        if not self.keys and not output:
            return []
        return output
