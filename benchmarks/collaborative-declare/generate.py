#!/usr/bin/env python3
"""Generate collaborative-DECLARE instances (the seller and the customer).

From Geatti, Montali, Rivkin 2023, Fig. 1(b) and Examples 2-7, with n orders
(one copy of all variables and rules per order, conjoined). The customer
(environment) controls set_k, pay_k, cancel_k; the seller (agent) controls
ship_k, refund_k. The seller moves first (-s 1). The process never ends: all
rules are evaluated on the infinite trace (unlike Def. 9 of the paper).

Per order k:
  phi_env  A(G(!(set && pay) && !(set && cancel) && !(pay && cancel)))  one activity at a time
           A(G(pay -> X(G(!pay))))                       pay at most once
           A(G(cancel -> X(G(!cancel))))                 cancel at most once
           (A(G(!pay))) || (E(F(set)))                   set an address if they pay
           A(G(ship -> G(!set && !cancel)))              after shipment, neither set nor cancel
  phi_agt  A(G(!(ship && refund)))                       one activity at a time
           A((G(!ship)) || ((!ship) U (set && !ship)))   ship only after an address
           A((G(!ship)) || ((!ship) U (pay && !ship)))   ship only after payment
           A((G(!refund)) || ((!refund) U (pay && !refund)))  refund only after payment
           A(G(cancel -> X(G(!ship))))                   do not ship after a cancellation
           AE(G(pay -> X(F(ship || refund))))            ship or refund after every payment
           (A(G(!refund))) || (E(F(cancel)))             refund only if cancelled (rules "ex7" only)
  phi_goal A(tt)                                         goal "none" (consistency)
           (A(G(!pay))) || (E(F(cancel))) || ((E(F(ship))) && (A(G(!refund))))
                                                         goal "delivery": paid and never cancelled
                                                         means shipped and not refunded
  hard     A(G(pay -> X(G(pay -> X(G(!ship && !refund))))))
                                                         the seller does nothing after a second payment

Expected (by hand, EAA/MAG/AAE):
  ex4 none R/R/R; ex4 delivery R/R/U; ex7 none or delivery R/U/U (phi_agt
  inconsistent under MAG); ex4 with the hard constraint, none or delivery R/U/U.

The hard constraint is conjoined to the whole formula, outside the
implication: pass the .hard.ltlfplus file to solve.py with --hard.

Usage: generate.py N {ex4,ex7} {none,delivery} OUTDIR
Writes n{N}-{rules}-{goal}.{env,agt,goal}.ltlfplus, n{N}.hard.ltlfplus and n{N}.part.
"""
import sys
from pathlib import Path


def conj(parts):
    return " && ".join(f"({p})" for p in parts)


def main():
    n, rules, goal_kind, out = int(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4])
    assert n >= 1 and rules in ("ex4", "ex7") and goal_kind in ("none", "delivery")
    ks = range(1, n + 1)

    env, agt, goal, hard = [], [], [], []
    for k in ks:
        st, pay, cancel, ship, refund = (f"{v}_{k}" for v in ("set", "pay", "cancel", "ship", "refund"))
        env += [
            f"A(G(!({st} && {pay}) && !({st} && {cancel}) && !({pay} && {cancel})))",
            f"A(G({pay} -> X(G(!{pay}))))",
            f"A(G({cancel} -> X(G(!{cancel}))))",
            f"(A(G(!{pay}))) || (E(F({st})))",
            f"A(G({ship} -> G(!{st} && !{cancel})))",
        ]
        agt += [
            f"A(G(!({ship} && {refund})))",
            f"A((G(!{ship})) || ((!{ship}) U ({st} && !{ship})))",
            f"A((G(!{ship})) || ((!{ship}) U ({pay} && !{ship})))",
            f"A((G(!{refund})) || ((!{refund}) U ({pay} && !{refund})))",
            f"A(G({cancel} -> X(G(!{ship}))))",
            f"AE(G({pay} -> X(F({ship} || {refund}))))",
        ]
        if rules == "ex7":
            agt.append(f"(A(G(!{refund}))) || (E(F({cancel})))")
        if goal_kind == "delivery":
            goal.append(f"(A(G(!{pay}))) || (E(F({cancel}))) || ((E(F({ship}))) && (A(G(!{refund}))))")
        hard.append(f"A(G({pay} -> X(G({pay} -> X(G(!{ship} && !{refund}))))))")

    out.mkdir(parents=True, exist_ok=True)
    stem = f"n{n}-{rules}-{goal_kind}"
    files = {
        f"{stem}.env.ltlfplus": conj(env),
        f"{stem}.agt.ltlfplus": conj(agt),
        f"{stem}.goal.ltlfplus": conj(goal) if goal else "A(tt)",
        f"n{n}.hard.ltlfplus": conj(hard),
        f"n{n}.part": ".inputs: " + " ".join(f"set_{k} pay_{k} cancel_{k}" for k in ks)
                      + "\n.outputs: " + " ".join(f"ship_{k} refund_{k}" for k in ks),
    }
    for name, text in files.items():
        (out / name).write_text(text + "\n")


if __name__ == "__main__":
    main()
