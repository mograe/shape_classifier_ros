cmake_minimum_required(VERSION 3.0.2)
project(shape_classifier_ros)

find_package(catkin REQUIRED COMPONENTS
  rospy
  sensor_msgs
  std_msgs
)

catkin_package()

catkin_install_python(
  PROGRAMS nodes/shape_classifier_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)

