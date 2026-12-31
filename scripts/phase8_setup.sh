#!/bin/bash
# Phase 8: gets the computer with the H100s ready, once. Started there, in the folder with questions.jsonl,
# phase8_ask.py and phase8_job.pbs:
#
#     bash phase8_setup.sh
#
# Installs vLLM in an environment of its own (the folder env) and fetches the LLM, 31 GB (the folder model). All of it
# stays in this folder, which has to be on one of the /Data disks. It uses no GPU. If it is interrupted, the same line
# goes on from there. The steps are in documents/context/phase8_context.md, section 4.

set -e  # stops at the first error
ls questions.jsonl phase8_ask.py phase8_job.pbs > /dev/null  # an error if one of them was not copied
disk=$(df --output=target . | tail -n 1)
if [[ $disk != /Data* ]]; then
    echo "This folder is on the disk $disk. Big files belong on a /Data disk: move the folder there and start again."
    exit 1
fi

source /apps/compilers/anaconda3/etc/profile.d/conda.sh
export PYTHONNOUSERSITE=1          # no packages from ~/.local
export HF_HOME="$PWD/model"
export HF_HUB_DISABLE_XET=1        # the other way to download may keep many cores busy
TMPDIR=$(mktemp -d "$PWD/tmp.XXXXXX")  # some GB while installing, not for the system's disk
export TMPDIR
trap 'rm -rf "$TMPDIR"' EXIT

env/bin/python -m pip --version > /dev/null 2>&1 ||
    conda create -y -p "$PWD/env" -c conda-forge --override-channels python=3.12 pip
conda activate "$PWD/env"
pip install --no-cache-dir vllm==0.36.0 --extra-index-url https://download.pytorch.org/whl/cu130
vllm download-kernels
hf download Qwen/Qwen3.8-27B-FP8 --revision c3a462cc3d38cf351f3b26cbd763469eeb74ef81

du -sh env model
echo "Everything is in place. The first session:  qsub -l walltime=03:00:00 -v ASK=check phase8_job.pbs"
