#!/usr/bin/env python3
"""Generate the instances of the final runs and the list of runs.

Usage: make_runs.py RESDIR [--vacuum-mode {--compact,--compact-all}] [--only FAMILY...]

Writes the instances to RESDIR/instances/<family>/ and one line per run to
RESDIR/runs.tsv:
  id  family  variant  n  form  stem  part  hard
where form is eaa, mag, aae or proper, and hard is the hard-constraint file
or "-". Every family uses its compact encoding.
"""
import argparse
import subprocess
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
FORMS = ["eaa", "mag", "aae", "proper"]


def generate(family, args, outdir):
    subprocess.run([sys.executable, str(BENCH / family / "generate.py"), *map(str, args)],
                   check=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("resdir", type=Path)
    p.add_argument("--vacuum-mode", default="--compact-all", choices=["--compact", "--compact-all"])
    p.add_argument("--only", nargs="+", help="families to include (default: all)")
    p.add_argument("--sizes", nargs="+", type=int, help="restrict n to these values")
    args = p.parse_args()

    inst = args.resdir / "instances"
    runs = []

    def add(family, variant, n, stem, part, forms=FORMS, hard="-"):
        if args.sizes and n not in args.sizes:
            return
        for form in forms:
            runs.append((family, variant, n, form, stem, part, hard))

    def want(family):
        return not args.only or family in args.only

    if want("robot-loading"):
        d = inst / "robot-loading"
        for n in range(1, 5):
            for goal in ("eventually", "immediate"):
                generate("robot-loading", [n, goal, d, "--compact-all"], d)
                add("robot-loading", goal, n, d / f"n{n}-{goal}", d / f"n{n}.part")
            for k in (5, 20, 80):
                generate("robot-loading", [n, "within", d, k, "--compact-all"], d)
                add("robot-loading", f"within{k}", n, d / f"n{n}-within{k}", d / f"n{n}.part")

    if want("tree-chopping"):
        d = inst / "tree-chopping"
        for n in range(1, 6):
            for v in ("terminating", "control"):
                generate("tree-chopping", [n, v, d, "--compact"], d)
                add("tree-chopping", v, n, d / f"n{n}-{v}", d / f"n{n}.part")

    if want("mandatory-stop"):
        d = inst / "mandatory-stop"
        for n in range(1, 6):
            for v in ("paper", "noclean"):
                generate("mandatory-stop", [n, v, d, "--compact"], d)
                add("mandatory-stop", v, n, d / f"n{n}-{v}", d / f"n{n}-{v}.part")

    if want("vacuum-robot"):
        d = inst / "vacuum-robot"
        for n in range(2, 6):
            for c in ("leaves", "stays"):
                for e in ("conditioned", "unconditioned"):
                    generate("vacuum-robot", [n, c, e, d, args.vacuum_mode], d)
                    add("vacuum-robot", f"{c}-{e}", n, d / f"n{n}-{c}-{e}", d / f"n{n}.part")

    if want("collaborative-declare"):
        d = inst / "collaborative-declare"
        for n in range(1, 4):
            for r in ("ex4", "ex7"):
                for g in ("none", "delivery"):
                    generate("collaborative-declare", [n, r, g, d], d)
                    add("collaborative-declare", f"{r}-{g}", n, d / f"n{n}-{r}-{g}", d / f"n{n}.part")
            for g in ("none", "delivery"):
                add("collaborative-declare", f"ex4-{g}+hard", n, d / f"n{n}-ex4-{g}", d / f"n{n}.part",
                    forms=["eaa", "mag", "aae"], hard=d / f"n{n}.hard.ltlfplus")

    args.resdir.mkdir(parents=True, exist_ok=True)
    with open(args.resdir / "runs.tsv", "w") as f:
        f.write("id\tfamily\tvariant\tn\tform\tstem\tpart\thard\n")
        for i, r in enumerate(runs, start=1):
            f.write("\t".join([str(i)] + [str(x) for x in r]) + "\n")
    print(f"{len(runs)} runs written to {args.resdir / 'runs.tsv'}")


if __name__ == "__main__":
    main()
