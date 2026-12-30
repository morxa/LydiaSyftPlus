# Benchmarks: agent and environment assumptions

An instance is three LTLf+ files, the environment assumption φ_env (`.env.ltlfplus`), the agent assumption φ_agt (`.agt.ltlfplus`) and the goal φ_goal (`.goal.ltlfplus`), plus a partition file. The agent always moves first (`-s 1`).

- **EAA:** φ_env → (φ_agt ∧ φ_goal)
- **AAE:** φ_agt ∧ (φ_env → φ_goal)
- **MAG:** solved by `build/bin/LydiaSyftMAG` with three Emerson-Lei games on one arena:
  1. ¬φ_env, whose losing region is V_env;
  2. φ_agt, whose winning region is W_agt;
  3. φ_agt ∧ (¬φ_env ∨ φ_goal), where leaving V_env ends the game, won if the state is in W_agt.

  If the environment cannot enforce φ_env, or the agent cannot enforce φ_agt, it reports that assumption as inconsistent.

## Solving an instance

```
benchmarks/solve.py [--form eaa aae mag] [--solver 0 1 2] [--hard FILE] [--timeout S] [--mem MB] STEM PART
```

The script reads `STEM.env.ltlfplus`, `STEM.agt.ltlfplus` and `STEM.goal.ltlfplus`. You can also pass the files with `--env`, `--agt` and `--goal`. It builds the formulas and runs `build/bin/LydiaSyftEL` once per formalization and solver: `-g 0` Emerson-Lei (the default), `-g 1` Manna-Pnueli, `-g 2` adversarial Manna-Pnueli. The default is `--form eaa aae`. With `mag`, it runs `LydiaSyftMAG` once (Emerson-Lei only, solver column `mag`). With `--hard FILE`, a hard constraint is conjoined to the whole EAA and AAE formula, and for MAG to φ_agt everywhere except in the consistency check of φ_agt. Each run is limited to `--timeout` seconds (default 1000) and `--mem` MB of address space (default 4000). The script prints one tab-separated line per run:

```
instance  formalization  solver  result  seconds  max_rss_mb
```

`result` is one of `REALIZABLE`, `UNREALIZABLE`, `TIMEOUT`, `MEMOUT` or `ERROR`, and for MAG also `ENV-INCONSISTENT` or `AGT-INCONSISTENT`.

## Regression tests

`benchmarks/regression.py` checks the EAA and AAE answers of small hand-derived cases with all three solvers, and the MAG answers with LydiaSyftMAG. ctest also runs it, as `formalization_regression`.

## Families

Each `generate.py` writes the instance files into OUTDIR. Its docstring gives the encoding and the usage.

| Family | Generator | Expected (EAA/MAG/AAE) |
|---|---|---|
| Robot loading | `robot-loading/generate.py N {immediate,eventually} OUTDIR`, `... N within OUTDIR K` | immediate R/R/U; eventually R/R/R; within K R/R/U |
| Tree chopping | `tree-chopping/generate.py N {terminating,control} OUTDIR` | terminating R/U/U; control R/R/R |
| Mandatory stop | `mandatory-stop/generate.py N {paper,noclean} OUTDIR` | paper R/R/R; noclean R/U/U |
| Vacuum robot | `vacuum-robot/generate.py N {leaves,stays} {conditioned,unconditioned} OUTDIR` (N ≥ 2) | leaves R/R/R; stays U/U/U |
| Collaborative DECLARE | `collaborative-declare/generate.py N {ex4,ex7} {none,delivery} OUTDIR`; the hard constraint is `nN.hard.ltlfplus`, for `--hard` | ex4 none R/R/R; ex4 delivery R/R/U; ex7 R/U/U (φ_agt inconsistent under MAG); ex4 with `--hard` R/U/U |

The robot-loading and tree-chopping generators also write the EAA and AAE formulas (`.eaa.ltlfplus`, `.aae.ltlfplus`) for running LydiaSyftEL directly.
