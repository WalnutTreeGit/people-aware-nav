cmake_minimum_required(VERSION 3.8)
project(people_layer)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)  # optimised code
endif()

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(nav2_costmap_2d REQUIRED)
find_package(pluginlib REQUIRED)
find_package(people_nav_msgs REQUIRED)
find_package(tf2_geometry_msgs REQUIRED)

add_library(people_layer SHARED src/people_layer.cpp)
target_include_directories(people_layer PRIVATE include)
ament_target_dependencies(people_layer
  rclcpp nav2_costmap_2d pluginlib people_nav_msgs tf2_geometry_msgs)

# Lets Nav2 find the plugin by name
pluginlib_export_plugin_description_file(nav2_costmap_2d people_layer.xml)

install(TARGETS people_layer DESTINATION lib)
install(DIRECTORY config DESTINATION share/${PROJECT_NAME})

if(BUILD_TESTING)
  find_package(ament_cmake_gtest REQUIRED)
  ament_add_gtest(test_comfort_zone test/test_comfort_zone.cpp)
  target_include_directories(test_comfort_zone PRIVATE include)
endif()

ament_package()
