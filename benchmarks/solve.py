#!/usr/bin/env python3
"""Solve an instance under the EAA and AAE formalizations.

An instance is three LTLf+ formula files (environment assumption, agent
assumption, goal) and a partition file. The script builds

  EAA = phi_env -> (phi_agt && phi_goal)
  AAE = phi_agt && (phi_env -> phi_goal)

and calls LydiaSyftEL on each with the agent moving first (-s 1). For MAG
(--form mag) it calls LydiaSyftMAG on the three files; MAG always uses
Emerson-Lei, so --solver does not apply and the solver column shows "mag".
--form proper runs the properness test (LydiaSyftMAG --properness-only); its
result column reads env=yes|no,agt=yes|no,safety=yes|no,prop2=yes|no: phi_env
proper, phi_agt proper for the agent, phi_agt syntactically safety, and
whether Proposition 2 applies.
Every run gets a time limit and an address-space limit.

With --hard FILE, a hard constraint is conjoined to the whole EAA and AAE
formula (outside the implication). For MAG it is conjoined to phi_agt
everywhere except in the consistency check of phi_agt.

Usage:
  solve.py [options] STEM PART
      reads STEM.env.ltlfplus, STEM.agt.ltlfplus and STEM.goal.ltlfplus
  solve.py [options] --env F --agt F --goal F PART

Prints one tab-separated line per run:
  instance  formalization  solver  result  seconds  max_rss_mb
with result REALIZABLE, UNREALIZABLE, TIMEOUT, MEMOUT (std::bad_alloc or an
out-of-memory message), CRASH-SIG<n> (killed by signal n) or ERROR, and for MAG
also ENV-INCONSISTENT or AGT-INCONSISTENT (the environment cannot enforce
phi_env, or the agent cannot enforce phi_agt).
"""
import argparse
import os
import resource
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

BIN_DIR = Path(__file__).resolve().parent.parent / "build" / "bin"
DEFAULT_BIN = BIN_DIR / "LydiaSyftEL"
DEFAULT_MAG_BIN = BIN_DIR / "LydiaSyftMAG"
FORMALIZATIONS = ("eaa", "aae", "mag")
FORMS = FORMALIZATIONS + ("proper",)


def eaa(env, agt, goal):
    return f"({env}) -> (({agt}) && ({goal}))"


def aae(env, agt, goal):
    return f"({agt}) && (({env}) -> ({goal}))"


BUILD = {"eaa": eaa, "aae": aae}


def read_formula(path):
    text = Path(path).read_text().strip()
    if not text:
        raise SystemExit(f"{path}: empty formula file")
    return text


def run_solver(formula, part, solver, binary, timeout, mem_mb):
    """Run LydiaSyftEL on one formula. Returns (result, seconds, max_rss_mb, output)."""
    with tempfile.NamedTemporaryFile("w", suffix=".ltlfplus", delete=False) as f:
        f.write(formula + "\n")
        formula_file = f.name
    try:
        cmd = [str(binary), "-i", formula_file, "-p", str(part), "-s", "1", "-g", str(solver)]
        return run_command(cmd, timeout, mem_mb)
    finally:
        os.unlink(formula_file)


def run_mag(env_file, agt_file, goal_file, part, binary, timeout, mem_mb, hard_file=None):
    """Run LydiaSyftMAG on the three files. Returns (result, seconds, max_rss_mb, output)."""
    cmd = [str(binary), "-e", str(env_file), "-a", str(agt_file), "-g", str(goal_file),
           "-p", str(part), "-s", "1"]
    if hard_file:
        cmd += ["--hard", str(hard_file)]
    return run_command(cmd, timeout, mem_mb)


PROPERNESS_LINES = {"env": "phi_env proper: ", "agt": "phi_agt proper for the agent: ",
                    "safety": "phi_agt safety (syntactic): ", "prop2": "Proposition 2 applies: "}


def run_properness(env_file, agt_file, goal_file, part, binary, timeout, mem_mb):
    """Run the properness test. Returns (result, seconds, max_rss_mb, output)."""
    cmd = [str(binary), "-e", str(env_file), "-a", str(agt_file), "-g", str(goal_file),
           "-p", str(part), "-s", "1", "--properness-only"]
    result, seconds, rss_mb, out = run_command(cmd, timeout, mem_mb)
    values = {}
    for line in out.splitlines():
        for key, prefix in PROPERNESS_LINES.items():
            if line.startswith(prefix):
                values[key] = line[len(prefix):].strip()
    if len(values) == len(PROPERNESS_LINES):
        result = ",".join(f"{k}={values[k]}" for k in PROPERNESS_LINES)
    return result, seconds, rss_mb, out


def run_command(cmd, timeout, mem_mb):
    def limit():
        if mem_mb:
            limit_bytes = mem_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, limit_bytes))

    start = time.monotonic()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            preexec_fn=limit, start_new_session=True)
    timed_out = threading.Event()

    def kill():
        timed_out.set()
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    timer = threading.Timer(timeout, kill)
    timer.start()
    out = proc.stdout.read().decode(errors="replace")
    _, status, usage = os.wait4(proc.pid, 0)
    timer.cancel()
    seconds = time.monotonic() - start
    rss_mb = usage.ru_maxrss / 1024

    if timed_out.is_set():
        return "TIMEOUT", seconds, rss_mb, out
    if "environment assumption is INCONSISTENT" in out:
        return "ENV-INCONSISTENT", seconds, rss_mb, out
    if "agent assumption is INCONSISTENT" in out:
        return "AGT-INCONSISTENT", seconds, rss_mb, out
    if "UNREALIZABLE" in out:
        return "UNREALIZABLE", seconds, rss_mb, out
    if "REALIZABLE" in out:
        return "REALIZABLE", seconds, rss_mb, out
    if "bad_alloc" in out or "memory" in out.lower():
        return "MEMOUT", seconds, rss_mb, out
    if os.WIFSIGNALED(status):
        # e.g. SIGSEGV or SIGABRT when an allocation fails without bad_alloc
        return f"CRASH-SIG{os.WTERMSIG(status)}", seconds, rss_mb, out
    return "ERROR", seconds, rss_mb, out


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("stem", nargs="?", help="instance stem (STEM.env.ltlfplus, ...)")
    p.add_argument("part", help="partition file")
    p.add_argument("--env")
    p.add_argument("--agt")
    p.add_argument("--goal")
    p.add_argument("--hard", help="LTLf+ file with a hard constraint")
    p.add_argument("--form", nargs="+", choices=FORMS, default=["eaa", "aae"])
    p.add_argument("--solver", nargs="+", type=int, choices=(0, 1, 2), default=[0],
                   help="0 Emerson-Lei, 1 Manna-Pnueli, 2 adversarial Manna-Pnueli (default 0)")
    p.add_argument("--timeout", type=float, default=1000, help="seconds per run (default 1000)")
    p.add_argument("--mem", type=int, default=4000,
                   help="address-space limit per run in MB, 0 for none (default 4000)")
    p.add_argument("--bin", type=Path, default=DEFAULT_BIN)
    p.add_argument("--mag-bin", type=Path, default=DEFAULT_MAG_BIN)
    p.add_argument("--verbose", action="store_true", help="print the solver output on ERROR")
    args = p.parse_args(argv)
    if args.stem:
        if args.env or args.agt or args.goal:
            p.error("give either STEM or --env/--agt/--goal")
        args.env, args.agt, args.goal = (f"{args.stem}.{k}.ltlfplus" for k in ("env", "agt", "goal"))
        args.name = Path(args.stem).name
    elif args.env and args.agt and args.goal:
        args.name = Path(args.goal).name.split(".")[0]
    else:
        p.error("give STEM or all of --env, --agt, --goal")
    if args.hard:
        args.name += "+hard"
    return args


def main(argv=None):
    args = parse_args(argv)
    parts = [read_formula(f) for f in (args.env, args.agt, args.goal)]
    hard = read_formula(args.hard) if args.hard else None
    for form in args.form:
        if form == "proper":
            result, seconds, rss, out = run_properness(args.env, args.agt, args.goal, args.part,
                                                       args.mag_bin, args.timeout, args.mem)
            print(f"{args.name}\tproper\tmag\t{result}\t{seconds:.2f}\t{rss:.0f}", flush=True)
            if result == "ERROR" and args.verbose:
                print(out, file=sys.stderr)
            continue
        if form == "mag":
            result, seconds, rss, out = run_mag(args.env, args.agt, args.goal, args.part,
                                                args.mag_bin, args.timeout, args.mem, args.hard)
            print(f"{args.name}\tmag\tmag\t{result}\t{seconds:.2f}\t{rss:.0f}", flush=True)
            if result == "ERROR" and args.verbose:
                print(out, file=sys.stderr)
            continue
        formula = BUILD[form](*parts)
        if hard:
            formula = f"({formula}) && ({hard})"
        for solver in args.solver:
            result, seconds, rss, out = run_solver(formula, args.part, solver, args.bin,
                                                   args.timeout, args.mem)
            print(f"{args.name}\t{form}\t{solver}\t{result}\t{seconds:.2f}\t{rss:.0f}", flush=True)
            if result == "ERROR" and args.verbose:
                print(out, file=sys.stderr)


if __name__ == "__main__":
    main()
