#!/usr/bin/env bash
# Start the ROS 2 container with this folder mounted at /ws and RViz shown on the Windows desktop.
# Usage: ./run.sh            -> a shell inside the container
#        ./run.sh <command>  -> run one command, e.g. ./run.sh ros2 launch nav2_bringup tb3_loopback_simulation.launch.py
# Runs as your WSL user, so files created inside the container belong to you, not root.
docker run -it --rm --net=host --ipc=host \
  --user "$(id -u):$(id -g)" -e HOME=/ws/.home \
  -e DISPLAY="$DISPLAY" -e QT_X11_NO_MITSHM=1 -e LIBGL_ALWAYS_SOFTWARE=1 \
  -v /tmp/.X11-unix:/tmp/.X11-unix \
  -v "$(cd "$(dirname "$0")" && pwd)":/ws \
  people-nav "${@:-bash}"
