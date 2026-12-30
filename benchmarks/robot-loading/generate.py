#!/usr/bin/env python3
"""Generate robot-loading instances in LydiaSyftPlus's LTLf+ syntax.

Robot i (agent variable try_i) tries to get loaded at its station; the
environment (variable loaded_i) loads it.

  phi_env  = AND_i  A(G(loaded_i -> try_i))          loading only while trying
                    AE(G(try_i -> F(loaded_i)))      every try is eventually answered
  phi_agt  = AND_i  A(G((try_i && !loaded_i) -> X(try_i)))   retry until loaded (X = weak next)
  phi_goal = AND_i  E(F(loaded_i))  [&& A(G(try_i -> loaded_i)) for goal immediate]
           = AND_i  E(loaded_i || X[!](loaded_i || X[!](...)))   for goal within K:
                    loaded within the first K steps (K occurrences of loaded_i)

Writes env/agt/goal files, the partition, and the Boolean reductions
  eaa = phi_env -> (phi_agt && phi_goal)
  aae = phi_agt && (phi_env -> phi_goal)
Each robot has one A(...) rule per player. With --compact-all, the A(...)
rules of all robots are merged into one A(...) per player (an equivalent
encoding with fewer colours); the AE rules stay as they are.

Usage: generate.py N {immediate,eventually} OUTDIR [--compact-all]
       generate.py N within OUTDIR K [--compact-all]
"""
import sys
from pathlib import Path


def conj(parts):
    return " && ".join(f"({p})" for p in parts)


def within(var, k):
    """var holds at one of the first k positions (X[!] is the strong next)."""
    f = var
    for _ in range(k - 1):
        f = f"{var} || X[!]({f})"
    return f


def merge_a(rules):
    """Merge the A(...) rules into one A(...), since A(f) && A(g) == A(f && g)."""
    a = [r[2:-1] for r in rules if r.startswith("A(")]
    rest = [r for r in rules if not r.startswith("A(")]
    return (["A(" + conj(a) + ")"] if a else []) + rest


def main():
    args = [a for a in sys.argv[1:] if a != "--compact-all"]
    compact = len(args) < len(sys.argv) - 1
    n, goal_kind, out = int(args[0]), args[1], Path(args[2])
    assert goal_kind in ("immediate", "eventually", "within")
    if goal_kind == "within":
        k = int(args[3])
        assert k >= 1
    rs = range(1, n + 1)
    env = [f"A(G(loaded{i} -> try{i}))" for i in rs] + [f"AE(G(try{i} -> F(loaded{i})))" for i in rs]
    agt = [f"A(G((try{i} && !loaded{i}) -> X(try{i})))" for i in rs]
    if compact:
        env, agt = merge_a(env), merge_a(agt)
    env, agt = conj(env), conj(agt)
    if goal_kind == "within":
        goal_parts = [f"E({within(f'loaded{i}', k)})" for i in rs]
    else:
        goal_parts = [f"E(F(loaded{i}))" for i in rs]
    if goal_kind == "immediate":
        goal_parts += [f"A(G(try{i} -> loaded{i}))" for i in rs]
    goal = conj(goal_parts)
    out.mkdir(parents=True, exist_ok=True)
    stem = f"n{n}-within{k}" if goal_kind == "within" else f"n{n}-{goal_kind}"
    files = {
        f"{stem}.env.ltlfplus": env,
        f"{stem}.agt.ltlfplus": agt,
        f"{stem}.goal.ltlfplus": goal,
        f"{stem}.eaa.ltlfplus": f"({env}) -> (({agt}) && ({goal}))",
        f"{stem}.aae.ltlfplus": f"({agt}) && (({env}) -> ({goal}))",
        f"n{n}.part": ".inputs: " + " ".join(f"loaded{i}" for i in rs)
                      + "\n.outputs: " + " ".join(f"try{i}" for i in rs),
    }
    for name, text in files.items():
        (out / name).write_text(text + "\n")


if __name__ == "__main__":
    main()
