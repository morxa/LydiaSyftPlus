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
Usage: generate.py N {immediate,eventually} OUTDIR
       generate.py N within OUTDIR K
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


def main():
    n, goal_kind, out = int(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    assert goal_kind in ("immediate", "eventually", "within")
    if goal_kind == "within":
        k = int(sys.argv[4])
        assert k >= 1
    rs = range(1, n + 1)
    env = conj([f"A(G(loaded{i} -> try{i}))" for i in rs]
               + [f"AE(G(try{i} -> F(loaded{i})))" for i in rs])
    agt = conj([f"A(G((try{i} && !loaded{i}) -> X(try{i})))" for i in rs])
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
