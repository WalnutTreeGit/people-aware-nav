"""Start everything with one command: Nav2, RViz and the people.

ros2 launch people_nav_bringup demo.launch.py scenario:=hospital
    start (0, 0), goal near (26, 8): next to the wall, where nobody walks
ros2 launch people_nav_bringup demo.launch.py scenario:=corridor
    start (0, 0), goal near (12, 0)
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution, PythonExpression
from launch_ros.actions import Node

CONFIG = '/ws/src/people_layer/config'


def generate_launch_description():
    scenario = LaunchConfiguration('scenario')
    nav2_launch = os.path.join(get_package_share_directory('nav2_bringup'),
                               'launch', 'tb3_loopback_simulation.launch.py')
    return LaunchDescription([
        DeclareLaunchArgument('scenario', default_value='hospital',
                              description='hospital or corridor'),
        DeclareLaunchArgument('params', default_value='nav2_params.yaml',
                              description='settings file in people_layer/config'),
        DeclareLaunchArgument('rviz', default_value='True'),
        DeclareLaunchArgument('people', default_value='True'),

        # Nav2, the simulated robot and RViz. The map has the same name as the scenario.
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(nav2_launch),
            launch_arguments={
                'map': PathJoinSubstitution(['/ws/maps', PythonExpression(
                    ["'", scenario, "' + '.yaml'"])]),
                'params_file': PathJoinSubstitution([CONFIG, LaunchConfiguration('params')]),
                'rviz_config_file': os.path.join(CONFIG, 'people.rviz'),
                'use_rviz': LaunchConfiguration('rviz'),
            }.items()),

        Node(package='people_sim', executable='people_sim', output='screen',
             parameters=[{'scenario': scenario}],
             condition=IfCondition(LaunchConfiguration('people'))),

        # Place the robot at (0, 0), like clicking "2D Pose Estimate"
        ExecuteProcess(output='log', cmd=[
            'ros2', 'topic', 'pub', '--times', '3', '--wait-matching-subscriptions', '1',
            '/initialpose', 'geometry_msgs/msg/PoseWithCovarianceStamped',
            '{header: {frame_id: map}, pose: {pose: {orientation: {w: 1.0}}}}']),
    ])
