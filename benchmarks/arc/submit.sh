#!/bin/bash
# Submit the final runs as one array job. Run from the checkout root on
# htc-login after build.sbatch has built build-arc/:
#
#   TAG=final benchmarks/arc/submit.sh                 # all families
#   TAG=pilot ONLY="vacuum-robot" SIZES="4" benchmarks/arc/submit.sh
#
# Knobs: TAG, TIMEOUT (s, default 1000), MEM_MB (address-space limit per run,
# default 32000; the job requests 4 GB more), CONSTRAINT (default Cascade Lake
# CPU nodes), VACUUM_MODE (--compact-all), ONLY, SIZES, SIF.
set -eu
TAG="${TAG:?set TAG}"
TIMEOUT="${TIMEOUT:-1000}"
MEM_MB="${MEM_MB:-32000}"
CONSTRAINT="${CONSTRAINT:-cpu&cpu_gen:Cascade_Lake}"
VACUUM_MODE="${VACUUM_MODE:---compact-all}"
SIF="${SIF:-agent-assumptions_env.sif}"
[ -x build-arc/bin/LydiaSyftEL ] && [ -x build-arc/bin/LydiaSyftMAG ] || { echo "build first"; exit 1; }
[ -z "$(git status --short --untracked-files=no)" ] || { echo "checkout is dirty"; git status --short; exit 1; }

RESDIR="results-$(date +%Y%m%dT%H%M%S)-$TAG"
mkdir -p "$RESDIR/out" "$RESDIR/results"
make_args=("$RESDIR" --vacuum-mode="$VACUUM_MODE")
[ -z "${ONLY:-}" ] || make_args+=(--only $ONLY)
[ -z "${SIZES:-}" ] || make_args+=(--sizes $SIZES)
apptainer_python() { srun --partition=devel --time=00:10:00 --mem=4G --cpus-per-task=1 \
  apptainer exec --bind "$PWD" "$SIF" python3 "$@"; }
apptainer_python benchmarks/arc/make_runs.py "${make_args[@]}"
count=$(($(wc -l < "$RESDIR/runs.tsv") - 1))

{
  echo "tag: $TAG"
  echo "commit: $(git rev-parse HEAD)"
  echo "image: $SIF $(sha256sum "$SIF" | cut -d' ' -f1)"
  echo "timeout: $TIMEOUT s per run; address-space limit: $MEM_MB MB per run; job memory: $((MEM_MB + 4000)) MB"
  echo "constraint: $CONSTRAINT; partition: short; 1 CPU per run"
  echo "vacuum mode: $VACUUM_MODE"
  echo "runs: $count"
} > "$RESDIR/run-info.txt"

job=$(sbatch --parsable --partition=short --cpus-per-task=1 --mem="$((MEM_MB + 4000))M" \
  --time=00:30:00 --constraint="$CONSTRAINT" --array="1-$count" \
  --job-name="aa-$TAG" --output="$RESDIR/out/%x-%a.out" --chdir="$PWD" \
  --export=ALL,RESDIR="$RESDIR",SIF="$SIF",TIMEOUT="$TIMEOUT",MEM_MB="$MEM_MB" \
  benchmarks/arc/run.sbatch)
echo "job: $job" >> "$RESDIR/run-info.txt"
echo "submitted $count runs as job $job; results in $RESDIR"
