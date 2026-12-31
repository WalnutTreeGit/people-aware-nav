# ROS 2 Jazzy + Nav2, for the people-aware navigation project
FROM ros:jazzy-ros-base
RUN apt-get update && apt-get install -y --no-install-recommends \
      ros-jazzy-navigation2 \
      ros-jazzy-nav2-bringup \
      ros-jazzy-nav2-loopback-sim \
      ros-jazzy-rviz2 \
      build-essential \
      python3-colcon-common-extensions \
    && rm -rf /var/lib/apt/lists/*
# Source ROS for every user's interactive shell (the container runs as your WSL user, not root)
RUN echo "source /opt/ros/jazzy/setup.bash" >> /etc/bash.bashrc \
 && echo "[ -f /ws/install/setup.bash ] && source /ws/install/setup.bash" >> /etc/bash.bashrc
WORKDIR /ws
