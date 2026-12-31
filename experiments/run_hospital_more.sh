#!/usr/bin/env bash
# Experiment 2, continued: 3 modes x 25 new starts = 75 runs (just under 2 hours).
# Together with the first 15 runs this gives 30 runs per mode.
# Every run is saved as soon as it ends. If the computer shuts off, start this script again:
# it skips the runs that are already saved and continues with the rest.
# Start it in the WSL terminal, NOT in the container:
#   ./experiments/run_hospital_more.sh
cd "$(dirname "$0")/.." || exit 1
OUT=experiments/results/hospital_more
mkdir -p "$OUT"
exec 9> "$OUT/running.log"
flock -n 9 || { echo "Already running"; exit 1; }
[ -e "$OUT/nav2_params.yaml" ] || cp experiments/results/hospital_2026-12-30_10-59-42/nav2_params.yaml "$OUT/"
GOAL="26.3 7.95"      # same goal as the first 15 runs
N=5                   # the first 15 runs used numbers 1 to 5
# Mixed order, so that stopping early still leaves starts spread over the whole range
for HEAD_START in 32 2 48 16 60 24 40 10 54 36 4 44 26 58 18 50 12 30 62 38 46 34 56 42 52; do
  N=$((N + 1))
  for MODE in none uniform adaptive; do    # modes take turns, so laptop load affects all equally
    grep -qs "^${MODE}_$N," "$OUT/results.csv" && continue      # already saved
    for TRY in 1 2 3; do   # try again only if a run ended without a result, never because of a bad one
      timeout 240 docker run --rm --user "$(id -u):$(id -g)" -e HOME=/ws/.home -e ROS_DOMAIN_ID=66 \
        -v "$PWD":/ws people-nav bash -c "
          source /opt/ros/jazzy/setup.bash; source /ws/install/setup.bash
          sed -E 's/comfort_mode: \"[a-z]*\"/comfort_mode: \"$MODE\"/; s/^      robot_base_frame: base_link/&\n      initial_transform_timeout: 60.0/' \
            /ws/$OUT/nav2_params.yaml > /tmp/params.yaml
          ros2 launch nav2_bringup tb3_loopback_simulation.launch.py use_rviz:=False \
            map:=/ws/maps/hospital.yaml params_file:=/tmp/params.yaml > /ws/$OUT/nav2_${MODE}_$N.log 2>&1 &
          python3 /ws/experiments/run_once.py ${MODE}_$N $HEAD_START /ws/$OUT hospital $GOAL"
      sync                 # write to disk now, in case the computer shuts off
      grep -qs "^${MODE}_$N," "$OUT/results.csv" && break
      echo "$MODE $N: no result (try $TRY)" | tee -a "$OUT/retries.txt"
    done
  done
done
echo "Saved: $(grep -c '^[a-z]*_[0-9]' "$OUT/results.csv") of 75 runs, in $OUT/results.csv"
