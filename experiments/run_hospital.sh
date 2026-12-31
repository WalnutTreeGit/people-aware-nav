#!/usr/bin/env bash
# Experiment 2: across the hospital map, 3 modes x 5 starts = 15 runs (about 20 minutes).
# Start it in the WSL terminal, NOT in the container:
#   ./experiments/run_hospital.sh
cd "$(dirname "$0")/.." || exit 1
OUT=experiments/results/hospital_$(date +%Y-%m-%d_%H-%M-%S)
mkdir -p "$OUT"
cp src/people_layer/config/nav2_params.yaml "$OUT/"
GOAL="26.3 7.95"      # next to a wall, where nobody walks
N=0
for HEAD_START in ${1:-0 7 14 21 28}; do   # seconds the people walk before the robot starts
  N=$((N + 1))
  for MODE in none uniform adaptive; do    # modes take turns, so laptop load affects all equally
    for TRY in 1 2 3; do   # try again only if Nav2 failed to START, never because of a bad result
      timeout 240 docker run --rm --user "$(id -u):$(id -g)" -e HOME=/ws/.home -e ROS_DOMAIN_ID=66 \
        -v "$PWD":/ws people-nav bash -c "
          source /opt/ros/jazzy/setup.bash; source /ws/install/setup.bash
          sed -E 's/comfort_mode: \"[a-z]*\"/comfort_mode: \"$MODE\"/; s/^      robot_base_frame: base_link/&\n      initial_transform_timeout: 60.0/' \
            /ws/$OUT/nav2_params.yaml > /tmp/params.yaml
          ros2 launch nav2_bringup tb3_loopback_simulation.launch.py use_rviz:=False \
            map:=/ws/maps/hospital.yaml params_file:=/tmp/params.yaml > /ws/$OUT/nav2_${MODE}_$N.log 2>&1 &
          python3 /ws/experiments/run_once.py ${MODE}_$N $HEAD_START /ws/$OUT hospital $GOAL" && break
      echo "$MODE $N: Nav2 did not start (try $TRY)"
    done
  done
done
echo "Results in $OUT/results.csv"
