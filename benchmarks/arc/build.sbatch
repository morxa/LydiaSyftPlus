#!/bin/bash
# Build LydiaSyftPlus inside the image into build-arc/ and run the regression
# tests. Submit from the checkout root on htc-login:
#
#   sbatch --chdir="$PWD" --export=ALL,SIF=agent-assumptions_env.sif benchmarks/arc/build.sbatch
#SBATCH --partition=short
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:30:00
#SBATCH --job-name=aa-build
#SBATCH --output=build-arc-%j.out
set -eu
SIF="${SIF:?set SIF to the image path}"
echo "job ${SLURM_JOB_ID:-?} on $(hostname), $(date -Iseconds)"
echo "commit: $(git rev-parse HEAD) dirty: $(git status --short | grep -vc '^??' || true)"
echo "image: $SIF $(sha256sum "$SIF" | cut -c1-16)"
apptainer exec --bind "$PWD" "$SIF" bash -c '
  cmake -B build-arc -DCMAKE_BUILD_TYPE=Release -DLYDIASYFT_ENABLE_TESTS=OFF -Wno-dev &&
  cmake --build build-arc -j "${SLURM_CPUS_PER_TASK:-4}" &&
  python3 benchmarks/regression.py --bin build-arc/bin/LydiaSyftEL --mag-bin build-arc/bin/LydiaSyftMAG'
echo "end $(date -Iseconds)"
