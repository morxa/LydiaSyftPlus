# Benchmarks: agent and environment assumptions

An instance is three LTLf+ files, the environment assumption φ_env (`.env.ltlfplus`), the agent assumption φ_agt (`.agt.ltlfplus`) and the goal φ_goal (`.goal.ltlfplus`), plus a partition file. The agent always moves first (`-s 1`).

- **EAA:** φ_env → (φ_agt ∧ φ_goal)
- **AAE:** φ_agt ∧ (φ_env → φ_goal)
- **MAG:** solved by `build/bin/LydiaSyftMAG` with three Emerson-Lei games on one arena:
  1. ¬φ_env, whose losing region is V_env;
  2. φ_agt, whose winning region is W_agt;
  3. φ_agt ∧ (¬φ_env ∨ φ_goal), where leaving V_env ends the game, won if the state is in W_agt.

  If the environment cannot enforce φ_env, or the agent cannot enforce φ_agt, it reports that assumption as inconsistent.
- **Properness test** (`LydiaSyftMAG --properness`, or `--properness-only`): whether Proposition 2 applies, i.e. φ_env is proper, and φ_agt is proper for the agent and a safety property. It reuses games 1 and 2 and adds one cooperative game per assumption, which gives the states from which it can still be satisfied:
  - φ_env is proper iff no reachable state is in that set but outside V_env;
  - φ_agt is proper iff after no reachable move of the agent does one response leave W_agt while another keeps φ_agt satisfiable.

  Safety is read off the formula (a conjunction of `A(...)` parts), which is sufficient but not necessary.

## Solving an instance

```
benchmarks/solve.py [--form eaa aae mag proper] [--solver 0 1 2] [--hard FILE] [--timeout S] [--mem MB] STEM PART
```

The script reads `STEM.env.ltlfplus`, `STEM.agt.ltlfplus` and `STEM.goal.ltlfplus`. You can also pass the files with `--env`, `--agt` and `--goal`. It builds the formulas and runs `build/bin/LydiaSyftEL` once per formalization and solver: `-g 0` Emerson-Lei (the default), `-g 1` Manna-Pnueli, `-g 2` adversarial Manna-Pnueli. The default is `--form eaa aae`. With `mag`, it runs `LydiaSyftMAG` once (Emerson-Lei only, solver column `mag`). With `--hard FILE`, a hard constraint is conjoined to the whole EAA and AAE formula, and for MAG to φ_agt everywhere except in the consistency check of φ_agt. Each run is limited to `--timeout` seconds (default 1000) and `--mem` MB of address space (default 4000). The script prints one tab-separated line per run:

```
instance  formalization  solver  result  seconds  max_rss_mb
```

`result` is one of `REALIZABLE`, `UNREALIZABLE`, `TIMEOUT`, `MEMOUT` or `ERROR`, and for MAG also `ENV-INCONSISTENT` or `AGT-INCONSISTENT`. For `proper` it reads `env=yes|no,agt=yes|no,safety=yes|no,prop2=yes|no`.

## Regression tests

`benchmarks/regression.py` checks the EAA and AAE answers of small hand-derived cases with all three solvers, the MAG answers with LydiaSyftMAG, and the properness test on six small cases. ctest also runs it, as `formalization_regression`.

## Families

Each `generate.py` writes the instance files into OUTDIR. Its docstring gives the encoding and the usage.

| Family | Generator | Expected (EAA/MAG/AAE) |
|---|---|---|
| Robot loading | `robot-loading/generate.py N {immediate,eventually} OUTDIR`, `... N within OUTDIR K` | immediate R/R/U; eventually R/R/R; within K R/R/U |
| Tree chopping | `tree-chopping/generate.py N {terminating,control} OUTDIR [--compact]` | terminating R/U/U; control R/R/R |
| Mandatory stop | `mandatory-stop/generate.py N {paper,noclean} OUTDIR [--compact]` | paper R/R/R; noclean R/U/U |
| Vacuum robot | `vacuum-robot/generate.py N {leaves,stays} {conditioned,unconditioned} OUTDIR` (N ≥ 2) | leaves R/R/R; stays U/U/U |
| Collaborative DECLARE | `collaborative-declare/generate.py N {ex4,ex7} {none,delivery} OUTDIR [--plain]`; the hard constraint is `nN.hard.ltlfplus`, for `--hard` | ex4 none R/R/R; ex4 delivery R/R/U; ex7 R/U/U (φ_agt inconsistent under MAG); ex4 with `--hard` R/U/U |

The robot-loading and tree-chopping generators also write the EAA and AAE formulas (`.eaa.ltlfplus`, `.aae.ltlfplus`) for running LydiaSyftEL directly.

**Compact encodings.** `--compact` (tree chopping, mandatory stop) and the default of collaborative DECLARE (`--plain` for the rule-by-rule version) write equivalent formulas with fewer colours. The A(...) rules of each tree, lab or order are merged into one A(...), since A(φ) ∧ A(ψ) ≡ A(φ ∧ ψ). In DECLARE, each rule whose truth value along a trace changes only finitely often becomes one AE(...), which gives its final value. Fairness and response rules stay as they are. This is much faster: tree chopping n = 3 goes from about 100 s to about 1 s.

**Size limit.** The Emerson-Lei solver (and so MAG and the properness test) builds its Zielonka tree from all 2^k subsets of the k colours. Beyond about 25 colours this exceeds 4 GB; collaborative DECLARE with n = 2 already fails there.
