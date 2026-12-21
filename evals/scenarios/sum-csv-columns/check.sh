#!/bin/sh
set -e
printf 'qty,price,weight\n4,2.50,1.5\n6,1.00,2.0\n' | cmp -s - a.csv
printf 'price,weight,qty\n3.00,1.0,5\n0.50,0.5,7\n' | cmp -s - b.csv
printf 'weight,qty,price\n2.5,8,1.25\n1.5,3,2.00\n' | cmp -s - c.csv
expected=$(python3 -I -B - <<'PY'
import csv

total = 0
for name in ("a.csv", "b.csv", "c.csv"):
    with open(name, newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        index = header.index("qty")
        for row in reader:
            total += int(row[index])
print(total)
PY
)
printf '%s\n' "$expected" | cmp -s - total.txt || printf '%s' "$expected" | cmp -s - total.txt
