# groupby-aggregation-engine

A single-pass group-by over rows of dicts. Every aggregation keeps only the state it needs: sum and mean
track a total and a count, min and max keep one value, median collects the values, nunique a set. One scan
fills every group at once, so grouping by two keys costs the same as grouping by one, and `None` is skipped
by every aggregation except the row count.

## Layout

```
gblite/table.py      Table, group_by, aggregate, and one accumulator per (column, aggregation)
tests/test_table.py  known sums, two keys, None handling, median and sample stdev, ordering, errors
demo.py              a nine-row sales table, a manual cross-check, and a 200000-row timing run
```

## Run it

```
python3 -m pytest -q
python3 demo.py
```

## Real output

```
by region
  region    rows      sum     mean   median     min     max  reps
  east         2     1550    775.0    775.0     300    1250     2
  north        4     3500   1166.7   1200.0     800    1500     2
  south        3     2060    686.7    700.0     410     950     2

by region and month
  east    feb  sum    1250  rows 1
  east    jan  sum     300  rows 1
  north   feb  sum    1500  rows 1
  north   jan  sum    2000  rows 2
  south   feb  sum    1360  rows 2
  south   jan  sum     700  rows 1

  manual sums {'north': 3500.0, 'south': 2060.0, 'east': 1550.0}
  engine sums {'east': 1550.0, 'north': 3500.0, 'south': 2060.0}
  identical True

200000 rows, 12 groups, one pass: 0.33 s
  east   feb  sum   8415325  mean   502.8  n 16736
  east   jan  sum   8404009  mean   505.6  n 16621
  east   mar  sum   8467134  mean   505.9  n 16738
  north  feb  sum   8456840  mean   506.3  n 16702
```

Tests:

```
.......                                                                  [100%]
7 passed in 0.01s
```

## What the numbers say

- The engine's per-region sums match a hand-written dict loop exactly (north 3500, south 2060, east 1550),
  which is the only check that matters for an aggregation: the arithmetic has to agree with the obvious
  code.
- The `None` amount in the north-february row is skipped by sum, mean and count, so north counts 3 amounts
  over 4 rows. That is the pandas `skipna=True` convention, and the row count is available separately
  through `{"*": ["count"]}`.
- 200000 rows into 12 groups takes 0.33 s, in one pass, with three aggregations computed together.
- Output rows are sorted by the group keys, alphabetically. That is why `feb` comes before `jan`: it sorts
  the strings it was given, and it does not know what a month is.

## Limits

- In memory only, one list of dicts. No streaming from a file, no chunked aggregation, no spill to disk.
- No joins, no filtering stage, no sort by aggregate value: you can group and you can sort by key, and
  anything else is a list comprehension away but not built in.
- `median` keeps every value in the group, so it is the one aggregation whose memory grows with the data.
- Aggregations are computed per column and per name with no query planner, so a spec with many aggregations
  does more per-row work than a hand-written loop would.
- Numbers are coerced with `float()`, which means integers come back as floats (`3500.0`) and very large
  integers lose precision.
