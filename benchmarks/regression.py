#!/usr/bin/env python3
"""Regression tests for the EAA, MAG and AAE formalizations and the properness test.

Each case gives phi_agt, phi_env and phi_goal over x (environment) and y
(agent), with atoms referring to the first position, and the expected
answers worked out by hand (R = realizable, U = unrealizable). EAA and AAE
are checked with each of the given solvers, MAG with LydiaSyftMAG
(Emerson-Lei only).

Usage: regression.py [--form eaa aae mag] [--solver 0 1 2] [--bin PATH]
                     [--mag-bin PATH] [--timeout S] [--mem MB]
Exits with status 1 if any answer differs from the expected one.
"""
import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solve  # noqa: E402

PARTITION = ".inputs: x\n.outputs: y\n"

# (source, phi_agt, phi_env, phi_goal, EAA, MAG, AAE)
CASES = [
    ("thm:form3:no-boolean, row 111", "A(tt)", "A(tt)", "A(tt)", "R", "R", "R"),
    ("thm:form3:no-boolean, row 110", "A(tt)", "A(tt)", "A(ff)", "U", "U", "U"),
    ("MAG note, row 011", "A(y)", "A(tt)", "A(!y)", "U", "U", "U"),
    ("MAG note, row 100", "A(tt)", "A(x)", "A(x)", "R", "R", "R"),
    ("thm:hierarchy, 2nd inclusion", "A(x || y)", "A(x)", "A(x && !y)", "R", "U", "U"),
    ("MAG note, row 000", "A(G(y))", "(A(x)) || (A(G(y)))", "A(x)", "R", "R", "U"),
    ("thm:hierarchy, 1st inclusion", "A(G(y))", "(A(x)) || (A(G(y)))",
     "(A(x)) || (E(F(!y)))", "R", "R", "U"),
    ("thm:form3:no-boolean, f(001) = 1", "(A(y)) -> (E(F(x)))", "E(F(x))", "A(y)",
     "R", "U", "U"),
    ("Table 1, third example", "E(F(y))", "E(F(x))", "E(!y U x)", "R", "U", "U"),
]

# Properness: (name, phi_agt, phi_env, phi_env proper, phi_agt proper for the
# agent, phi_agt syntactically safety). Derived by hand; the first case is from
# theory.md, the others are ours.
PROPER_CASES = [
    ("x || y not proper for the agent", "A(x || y)", "A(tt)", "yes", "no", "yes"),
    ("G y proper, safety", "A(G(y))", "A(x)", "yes", "yes", "yes"),
    ("F y proper, not safety; F x proper", "E(F(y))", "E(F(x))", "yes", "yes", "no"),
    ("env x || G y not proper", "A(tt)", "(A(x)) || (A(G(y)))", "no", "yes", "yes"),
    ("env G(x -> X y) not proper", "A(tt)", "A(G(x -> X(y)))", "no", "yes", "yes"),
    ("GF y proper, not safety", "AE(F(y && X(ff)))", "A(tt)", "yes", "yes", "no"),
]

SHORT = {"REALIZABLE": "R", "UNREALIZABLE": "U"}


def main():
    p = argparse.ArgumentParser(description="EAA, MAG and AAE regression tests")
    p.add_argument("--form", nargs="+", choices=solve.FORMS, default=list(solve.FORMS))
    p.add_argument("--solver", nargs="+", type=int, choices=(0, 1, 2), default=[0, 1, 2])
    p.add_argument("--bin", type=Path, default=solve.DEFAULT_BIN)
    p.add_argument("--mag-bin", type=Path, default=solve.DEFAULT_MAG_BIN)
    p.add_argument("--timeout", type=float, default=60)
    p.add_argument("--mem", type=int, default=4000)
    args = p.parse_args()

    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        part = Path(tmp) / "xy.part"
        part.write_text(PARTITION)
        for k, (source, agt, env, goal, exp_eaa, exp_mag, exp_aae) in enumerate(CASES):
            files = {}
            for name, text in (("env", env), ("agt", agt), ("goal", goal)):
                files[name] = Path(tmp) / f"case{k}.{name}.ltlfplus"
                files[name].write_text(text + "\n")
            expected = {"eaa": exp_eaa, "mag": exp_mag, "aae": exp_aae}
            for form in (f for f in args.form if f != "proper"):
                if form == "mag":
                    runs = [("mag", lambda: solve.run_mag(
                        files["env"], files["agt"], files["goal"], part,
                        args.mag_bin, args.timeout, args.mem))]
                else:
                    formula = solve.BUILD[form](env, agt, goal)
                    runs = [(f"-g {g}", lambda g=g: solve.run_solver(
                        formula, part, g, args.bin, args.timeout, args.mem))
                        for g in args.solver]
                for label, run in runs:
                    result, seconds, _, out = run()
                    got = SHORT.get(result, result)
                    ok = got == expected[form]
                    failures += not ok
                    print(f"{'ok  ' if ok else 'FAIL'} {source:36} {form} {label}: "
                          f"expected {expected[form]}, got {got} ({seconds:.2f} s)", flush=True)
                    if not ok and result == "ERROR":
                        print(out, file=sys.stderr)
        if "proper" in args.form:
            goal = Path(tmp) / "true.goal.ltlfplus"
            goal.write_text("A(tt)\n")
            for k, (name, agt, env, *expected) in enumerate(PROPER_CASES):
                files = {}
                for kind, text in (("env", env), ("agt", agt)):
                    files[kind] = Path(tmp) / f"proper{k}.{kind}.ltlfplus"
                    files[kind].write_text(text + "\n")
                want = ",".join(f"{key}={v}" for key, v in zip(("env", "agt", "safety"), expected))
                result, seconds, _, out = solve.run_properness(
                    files["env"], files["agt"], goal, part, args.mag_bin, args.timeout, args.mem)
                got = ",".join(result.split(",")[:3])
                ok = got == want
                failures += not ok
                print(f"{'ok  ' if ok else 'FAIL'} {name:36} proper: "
                      f"expected {want}, got {got} ({seconds:.2f} s)", flush=True)
                if not ok and "=" not in result:
                    print(out, file=sys.stderr)
    print(f"{failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
