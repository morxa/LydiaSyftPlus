#!/usr/bin/env python3
"""Generate vacuum-robot instances in LTLf+ syntax.

From Camacho, Bienvenu, McIlraith 2018 (KR), the vacuum robot example, with
n rooms (n = 2 is the paper's instance). The agent controls vac_i; the
environment controls clean_i and cat_i.

The agent moves first (-s 1): the action of step t produces the fluents of
step t, and its preconditions refer to the fluents of step t-1. Step 0 only
sets the initial state.

  eff_i    = !clean_i && !cat_i && X[!](vac_i && AND_{j != i} !vac_j)
                                       correct execution (variant "conditioned")
           = X[!](vac_i)               any execution (variant "unconditioned")
  phi_env  = AND_i  A(G((clean_i || eff_i) -> X(clean_i)))    clean after vacuuming, stays clean
                    A(G((!clean_i && !(eff_i)) -> X(!clean_i)))  does not become clean otherwise
             && A(G(the cat is in exactly one room))
             && AND_i AE(F(!cat_i && X(ff)))   the cat leaves room i again and again
                                               (only in cat variant "leaves")
  phi_agt  = AND_i  A(G(X[!](vac_i) -> (!clean_i && !cat_i)))  vacuum only dirty cat-free rooms
             && AND_{i<j} A(G(!(vac_i && vac_j)))               one room at a time
  phi_goal = E(F(clean_1 && ... && clean_n))

Expected (by hand), either effect variant: leaves EAA R, AAE R; stays U, U.
With n = 1 and "leaves", phi_env is unsatisfiable (the cat must be in room 1),
so n >= 2.

With --compact, the A(...) rules of each room in phi_env are merged into one
A(...), and all A(...) rules of phi_agt into one (an equivalent encoding with
fewer colours); with --compact-all, all A(...) rules of phi_env are merged
into one as well, including the cat rule. The AE rules stay as they are.

Usage: generate.py N {leaves,stays} {conditioned,unconditioned} OUTDIR [--compact|--compact-all]
Writes n{N}-{cat}-{effects}.{env,agt,goal}.ltlfplus and n{N}.part.
"""
import sys
from pathlib import Path


def conj(parts):
    return " && ".join(f"({p})" for p in parts)


def merge_a(rules):
    """Merge the A(...) rules into one A(...), since A(f) && A(g) == A(f && g)."""
    a = [r[2:-1] for r in rules if r.startswith("A(")]
    rest = [r for r in rules if not r.startswith("A(")]
    return (["A(" + conj(a) + ")"] if a else []) + rest


def main():
    flags = {"--compact", "--compact-all"}
    args = [a for a in sys.argv[1:] if a not in flags]
    mode = next((a for a in sys.argv[1:] if a in flags), None)
    n, cat, effects, out = int(args[0]), args[1], args[2], Path(args[3])
    assert cat in ("leaves", "stays") and effects in ("conditioned", "unconditioned")
    assert n >= 2, "n = 1 makes phi_env unsatisfiable with the cat leaving"
    rs = range(1, n + 1)

    def eff(i):
        if effects == "unconditioned":
            return f"X[!](vac_{i})"
        alone = conj([f"vac_{i}"] + [f"!vac_{j}" for j in rs if j != i])
        return f"!clean_{i} && !cat_{i} && X[!]({alone})"

    env = []
    for i in rs:
        room = [f"A(G((clean_{i} || ({eff(i)})) -> X(clean_{i})))",
                f"A(G((!clean_{i} && !({eff(i)})) -> X(!clean_{i})))"]
        env += merge_a(room) if mode == "--compact" else room
    cat_one = conj([" || ".join(f"cat_{i}" for i in rs)]
                   + [f"!(cat_{i} && cat_{j})" for i in rs for j in rs if i < j])
    env.append(f"A(G({cat_one}))")
    if cat == "leaves":
        env += [f"AE(F(!cat_{i} && X(ff)))" for i in rs]
    agt = ([f"A(G((X[!](vac_{i})) -> (!clean_{i} && !cat_{i})))" for i in rs]
           + [f"A(G(!(vac_{i} && vac_{j})))" for i in rs for j in rs if i < j])
    goal = "E(F(" + " && ".join(f"clean_{i}" for i in rs) + "))"
    if mode == "--compact-all":
        env = merge_a(env)
    if mode:
        agt = merge_a(agt)

    out.mkdir(parents=True, exist_ok=True)
    stem = f"n{n}-{cat}-{effects}"
    files = {
        f"{stem}.env.ltlfplus": conj(env),
        f"{stem}.agt.ltlfplus": conj(agt),
        f"{stem}.goal.ltlfplus": goal,
        f"n{n}.part": ".inputs: " + " ".join(f"clean_{i} cat_{i}" for i in rs)
                      + "\n.outputs: " + " ".join(f"vac_{i}" for i in rs),
    }
    for name, text in files.items():
        (out / name).write_text(text + "\n")


if __name__ == "__main__":
    main()
