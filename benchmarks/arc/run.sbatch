#!/bin/bash
# One run of runs.tsv per array task. Submit with benchmarks/arc/submit.sh,
# which sets RESDIR, SIF, TIMEOUT and MEM_MB and the array range.
set -u
RESDIR="${RESDIR:?}"; SIF="${SIF:?}"; TIMEOUT="${TIMEOUT:?}"; MEM_MB="${MEM_MB:?}"
id="${SLURM_ARRAY_TASK_ID:?}"
line=$(awk -F'\t' -v id="$id" '$1 == id' "$RESDIR/runs.tsv")
[ -n "$line" ] || { echo "no run $id"; exit 1; }
IFS=$'\t' read -r _ family variant n form stem part hard <<< "$line"

cpu=$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ *//')
echo "run $id: $family $variant n=$n $form on $(hostname) ($cpu), job ${SLURM_JOB_ID:-?}"
args=("$stem" "$part" --form "$form" --timeout "$TIMEOUT" --mem "$MEM_MB"
      --bin build-arc/bin/LydiaSyftEL --mag-bin build-arc/bin/LydiaSyftMAG --verbose)
[ "$hard" = "-" ] || args+=(--hard "$hard")

out=$(apptainer exec --bind "$PWD" "$SIF" python3 benchmarks/solve.py "${args[@]}")
rc=$?
echo "$out"
# instance form solver result seconds max_rss_mb -> keep result, seconds, max_rss_mb
IFS=$'\t' read -r _ _ _ result seconds rss <<< "$out"
printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
  "$id" "$family" "$variant" "$n" "$form" "${result:-ERROR-rc$rc}" "${seconds:-}" "${rss:-}" \
  "$(hostname)" "$cpu" "${SLURM_ARRAY_JOB_ID:-?}_$id" "$rc" > "$RESDIR/results/$id.tsv"
