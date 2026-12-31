cmake_minimum_required(VERSION 3.8)
project(people_nav_msgs)

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(std_msgs REQUIRED)

# Generates the Python and C++ code from the .msg files
rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/Person.msg"
  "msg/PersonArray.msg"
  DEPENDENCIES geometry_msgs std_msgs
)

ament_export_dependencies(rosidl_default_runtime)
ament_package()
