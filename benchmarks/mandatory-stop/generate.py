#!/usr/bin/env python3
"""Generate mandatory-stop instances (the cleaning robot) in LTLf+ syntax.

From De Giacomo, Di Stasio, Perelli, Zhu 2021 (KR), Example 1, with n labs
(n = 1 is the paper's instance). The agent controls wait, clean_i, get_out_i
and stop; the environment controls dust_i and out_i.

The agent moves first (-s 1): the action of step t produces the fluents of
step t, and its conditions refer to the fluents of step t-1. Step 0 only
sets the initial state. Effects hold only if exactly one action is chosen
(one(a) below); otherwise e.g. wait && get_out_i would have contradicting
effects and phi_env would not be proper.

  phi_env  = AND_i  A(dust_i && !out_i)                                 initial state
                    A(G((!out_i && X[!](one(clean_i))) -> X[!](!out_i && !dust_i)))
                    A(G(X[!](one(wait)) -> (out_i <-> X[!](out_i))))
                    A(G(X[!](one(get_out_i)) -> (dust_i <-> X[!](dust_i))))
                    A(G((!out_i && X[!](one(get_out_i))) -> X[!](out_i)))
                    AE(F(one(wait) && X(ff))) -> AE(F(!dust_i && X(ff)))
                                     waiting infinitely often clears the dust infinitely often
                    A(G(X[!](one(clean_k) || one(get_out_k) for k != i)
                        -> ((dust_i <-> X[!](dust_i)) && (out_i <-> X[!](out_i)))))
                                     acting in another lab changes nothing in lab i (n >= 2)
  phi_agt  = E(F(stop)) && A(G(stop -> X(stop))) && A(G(stop -> no other action))
                                     not stop until stop for good
  phi_goal = AND_i  E(!stop U (out_i && !dust_i && !stop))
                                     before stopping, out of lab i while it is clean

Variant "paper" has the action clean_i, variant "noclean" does not.
Expected (by hand, EAA/MAG/AAE): paper R/R/R; noclean R/U/U.

With --compact, the A(...) rules of each lab in phi_env are merged into one
A(...), and so are the A(...) rules of phi_agt (an equivalent encoding with
fewer colours); the fairness rules stay as they are.

Usage: generate.py N {paper,noclean} OUTDIR [--compact]
Writes n{N}-{variant}.{env,agt,goal}.ltlfplus and n{N}-{variant}.part.
"""
import sys
from pathlib import Path


def conj(parts):
    return " && ".join(f"({p})" for p in parts)


def main():
    args = [a for a in sys.argv[1:] if a != "--compact"]
    compact = len(args) < len(sys.argv) - 1
    n, variant, out = int(args[0]), args[1], Path(args[2])
    assert variant in ("paper", "noclean") and n >= 1
    rs = range(1, n + 1)
    actions = ["wait"] + [f"get_out_{i}" for i in rs] + ["stop"]
    if variant == "paper":
        actions[1:1] = [f"clean_{i}" for i in rs]

    def one(a):
        return conj([a] + [f"!{b}" for b in actions if b != a])

    env = []
    for i in rs:
        start = len(env)
        env.append(f"A(dust_{i} && !out_{i})")
        if variant == "paper":
            env.append(f"A(G((!out_{i} && X[!]({one(f'clean_{i}')})) -> X[!](!out_{i} && !dust_{i})))")
        env.append(f"A(G((X[!]({one('wait')})) -> (out_{i} <-> X[!](out_{i}))))")
        env.append(f"A(G((X[!]({one(f'get_out_{i}')})) -> (dust_{i} <-> X[!](dust_{i}))))")
        env.append(f"A(G((!out_{i} && X[!]({one(f'get_out_{i}')})) -> X[!](out_{i})))")
        env.append(f"(AE(F(({one('wait')}) && X(ff)))) -> (AE(F(!dust_{i} && X(ff))))")
        elsewhere = [one(a) for a in actions
                     if a.startswith(("clean_", "get_out_")) and not a.endswith(f"_{i}")]
        if elsewhere:
            env.append(f"A(G((X[!]({' || '.join(f'({o})' for o in elsewhere)})) -> "
                       f"((dust_{i} <-> X[!](dust_{i})) && (out_{i} <-> X[!](out_{i})))))")
        if compact:
            # merge this lab's A(...) rules; the fairness rule is not an A rule
            lab = env[start:]
            rules = [r[2:-1] for r in lab if r.startswith("A(")]
            env[start:] = ["A(" + conj(rules) + ")"] + [r for r in lab if not r.startswith("A(")]
    others = " || ".join(a for a in actions if a != "stop")
    if compact:
        agt = ["E(F(stop))", f"A((G(stop -> X(stop))) && (G(stop -> !({others}))))"]
    else:
        agt = ["E(F(stop))", "A(G(stop -> X(stop)))", f"A(G(stop -> !({others})))"]
    goal = [f"E((!stop) U (out_{i} && !dust_{i} && !stop))" for i in rs]

    out.mkdir(parents=True, exist_ok=True)
    stem = f"n{n}-{variant}"
    files = {
        f"{stem}.env.ltlfplus": conj(env),
        f"{stem}.agt.ltlfplus": conj(agt),
        f"{stem}.goal.ltlfplus": conj(goal),
        f"{stem}.part": ".inputs: " + " ".join(f"dust_{i} out_{i}" for i in rs)
                        + "\n.outputs: " + " ".join(actions),
    }
    for name, text in files.items():
        (out / name).write_text(text + "\n")


if __name__ == "__main__":
    main()
