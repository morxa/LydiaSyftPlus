#!/usr/bin/env python3
"""Merge the per-run results of a cluster batch into one TSV file.

Usage: collect.py RESDIR   -> RESDIR/results.tsv

Columns: id, family, variant, n, formalization, answer, wall_s, peak_mem_mb,
node, cpu_model, job, rc. Runs without a result file (still pending, or the
job died before writing it) are listed with answer MISSING. Standard library
only (runs with the login node's python3).
"""
import csv
import sys
from pathlib import Path

COLUMNS = ["id", "family", "variant", "n", "formalization", "answer", "wall_s",
           "peak_mem_mb", "node", "cpu_model", "job", "rc"]


def main():
    resdir = Path(sys.argv[1])
    with open(resdir / "runs.tsv") as f:
        runs = list(csv.DictReader(f, delimiter="\t"))
    rows, missing = [], 0
    for run in runs:
        path = resdir / "results" / f"{run['id']}.tsv"
        if path.exists():
            rows.append(path.read_text().rstrip("\n").split("\t"))
        else:
            missing += 1
            rows.append([run["id"], run["family"], run["variant"], run["n"], run["form"],
                         "MISSING", "", "", "", "", "", ""])
    rows.sort(key=lambda r: int(r[0]))
    with open(resdir / "results.tsv", "w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(COLUMNS)
        w.writerows(rows)
    counts = {}
    for r in rows:
        key = r[5].split(",")[0] if "=" in r[5] else r[5]
        counts[key] = counts.get(key, 0) + 1
    print(f"{len(rows)} runs, {missing} missing; answers: {counts}")
    print(f"written to {resdir / 'results.tsv'}")


if __name__ == "__main__":
    main()
