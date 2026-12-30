#!/usr/bin/env python3
"""Generate tree-chopping instances in LydiaSyftPlus's LTLf+ syntax.

n trees. The agent controls chop_i and stop, the environment controls
down_i; the agent moves first in each step (-s 1).

  phi_env  = AND_i  A((down_i -> chop_i) && G((!down_i && X[!](down_i)) -> X[!](chop_i)))
                                                   a tree falls only when chopped
                    A(G(down_i -> X(down_i)))      a fallen tree stays down
                    AE(F(chop_i && X(ff))) -> E(F(down_i))
                                                   fairness: chopping infinitely often fells it
  phi_agt  = E(F(stop)) && A(G(stop -> X(stop))) && AND_i A(G(stop -> !chop_i))
                                                   termination (variant "terminating")
           = A(tt)                                 no requirement (variant "control")
  phi_goal = AND_i  E(F(down_i)) && A(G(stop -> down_i))

X is the weak next and X[!] the strong one, so X(ff) holds exactly at the last
position of a prefix and AE(F(chop_i && X(ff))) says "chop_i infinitely often".
A bare true is not an LTLf+ formula, hence A(tt) for the control variant.

Writes env/agt/goal files, the partition, and the Boolean reductions
  eaa = phi_env -> (phi_agt && phi_goal)
  aae = phi_agt && (phi_env -> phi_goal)
With --compact, the A(...) rules of each tree in phi_env are merged into one
A(...), and so are all A(...) rules of phi_agt (an equivalent encoding with
fewer colours); the fairness rules stay as they are.

Usage: generate.py N {terminating,control} OUTDIR [--compact]
"""
import sys
from pathlib import Path


def conj(parts):
    return " && ".join(f"({p})" for p in parts)


def main():
    args = [a for a in sys.argv[1:] if a != "--compact"]
    compact = len(args) < len(sys.argv) - 1
    n, variant, out = int(args[0]), args[1], Path(args[2])
    assert variant in ("terminating", "control")
    rs = range(1, n + 1)
    fairness = [f"(AE(F(chop_{i} && X(ff)))) -> (E(F(down_{i})))" for i in rs]
    if compact:
        env = conj([f"A(((down_{i} -> chop_{i}) && G((!down_{i} && X[!](down_{i})) -> X[!](chop_{i})))"
                    f" && (G(down_{i} -> X(down_{i}))))" for i in rs] + fairness)
    else:
        env = conj(
            [f"A((down_{i} -> chop_{i}) && G((!down_{i} && X[!](down_{i})) -> X[!](chop_{i})))" for i in rs]
            + [f"A(G(down_{i} -> X(down_{i})))" for i in rs]
            + fairness)
    if variant == "terminating" and compact:
        agt = conj(["E(F(stop))",
                    "A(" + conj(["G(stop -> X(stop))"] + [f"G(stop -> !chop_{i})" for i in rs]) + ")"])
    elif variant == "terminating":
        agt = conj(["E(F(stop))", "A(G(stop -> X(stop)))"]
                   + [f"A(G(stop -> !chop_{i}))" for i in rs])
    else:
        agt = "A(tt)"
    goal = conj([f"E(F(down_{i}))" for i in rs]
                + [f"A(G(stop -> down_{i}))" for i in rs])
    out.mkdir(parents=True, exist_ok=True)
    stem = f"n{n}-{variant}"
    files = {
        f"{stem}.env.ltlfplus": env,
        f"{stem}.agt.ltlfplus": agt,
        f"{stem}.goal.ltlfplus": goal,
        f"{stem}.eaa.ltlfplus": f"({env}) -> (({agt}) && ({goal}))",
        f"{stem}.aae.ltlfplus": f"({agt}) && (({env}) -> ({goal}))",
        f"n{n}.part": ".inputs: " + " ".join(f"down_{i}" for i in rs)
                      + "\n.outputs: " + " ".join(f"chop_{i}" for i in rs) + " stop",
    }
    for name, text in files.items():
        (out / name).write_text(text + "\n")


if __name__ == "__main__":
    main()
