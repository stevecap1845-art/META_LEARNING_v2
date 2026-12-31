#!/bin/bash
# Phase 8: submits phase8_job.pbs 24 times, because every part of a card may be in use. The first try starts now, and
# then one every half hour. A try that finds no free part ends after ten minutes, so the job's cores are free again
# until the next. Each try also waits until the one before has ended: two never run at a time, and once every question
# has its answer, the rest end at once. Run it in the folder with the job:
#
#     bash phase8_tries.sh ASK=trial
#
# What follows the name goes to the job, as after qsub's -v (phase8_job.pbs).

: "${1:?is missing: bash phase8_tries.sh ASK=trial}"
if [ -n "$(qselect -u "$USER")" ]; then
    qstat -u "$USER"
    echo "Nothing was submitted, because you still have the jobs above. Leave one that runs (R) alone."
    echo "This removes those that only wait:  qselect -u \$USER -s HQW | xargs -r qdel"
    exit 1
fi
last=$(qsub -v "$1" phase8_job.pbs) || exit
for n in {1..23}; do
    at=$(date -d "$((30 * n)) minutes" +%Y%m%d%H%M)
    last=$(qsub -a "$at" -W "depend=afterany:$last" -v "$1" phase8_job.pbs) || break
done
qstat -u "$USER"
