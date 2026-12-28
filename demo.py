"""Group a sales table by region and by region-month, cross-check the sums, then time a big scan."""
import random
import time

from gblite import Table

rows = [
    {"region": "north", "month": "jan", "amount": 1200.0, "rep": "sara"},
    {"region": "north", "month": "jan", "amount": 800.0, "rep": "omar"},
    {"region": "north", "month": "feb", "amount": 1500.0, "rep": "sara"},
    {"region": "north", "month": "feb", "amount": None, "rep": "omar"},
    {"region": "south", "month": "jan", "amount": 700.0, "rep": "hala"},
    {"region": "south", "month": "feb", "amount": 950.0, "rep": "hala"},
    {"region": "south", "month": "feb", "amount": 410.0, "rep": "omar"},
    {"region": "east", "month": "jan", "amount": 300.0, "rep": "sara"},
    {"region": "east", "month": "feb", "amount": 1250.0, "rep": "hala"},
]
table = Table(rows)

print("by region")
result = table.group_by("region").aggregate(
    {"amount": ["sum", "mean", "median", "min", "max", "count"], "rep": ["nunique"], "*": ["count"]}
)
header = f"  {'region':<8} {'rows':>5} {'sum':>8} {'mean':>8} {'median':>8} {'min':>7} {'max':>7} {'reps':>5}"
print(header)
for row in result:
    print(f"  {row['region']:<8} {row['count']:>5} {row['amount_sum']:>8.0f} {row['amount_mean']:>8.1f} "
          f"{row['amount_median']:>8.1f} {row['amount_min']:>7.0f} {row['amount_max']:>7.0f} {row['rep_nunique']:>5}")

print()
print("by region and month")
for row in table.group_by("region", "month").aggregate({"amount": ["sum", "count"]}):
    print(f"  {row['region']:<7} {row['month']:<4} sum {row['amount_sum']:>7.0f}  rows {row['amount_count']}")

manual = {}
for row in rows:
    if row["amount"] is not None:
        manual[row["region"]] = manual.get(row["region"], 0.0) + row["amount"]
engine = {row["region"]: row["amount_sum"] for row in result}
print()
print(f"  manual sums {manual}")
print(f"  engine sums {engine}")
print(f"  identical {manual == engine}")

rng = random.Random(0)
regions = ["north", "south", "east", "west"]
big = [{"region": rng.choice(regions), "month": rng.choice(["jan", "feb", "mar"]),
        "amount": rng.uniform(10, 1000)} for _ in range(200_000)]
start = time.perf_counter()
grouped = Table(big).group_by("region", "month").aggregate({"amount": ["sum", "mean", "count"]})
seconds = time.perf_counter() - start
print()
print(f"200000 rows, 12 groups, one pass: {seconds:.2f} s")
for row in grouped[:4]:
    print(f"  {row['region']:<6} {row['month']}  sum {row['amount_sum']:>9.0f}  mean {row['amount_mean']:>7.1f}  n {row['amount_count']}")
