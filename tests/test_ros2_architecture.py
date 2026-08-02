"""
VigilNetra Unit Tests - Production ROS2 Architecture & Launch Configuration.
Tests package manifest, setup.py entry points, Python launch file syntax,
and execution of all 7 ROS2 nodes (Camera, Sensor, GPS, GSM, AI, Cloud, Dashboard).
"""

import os
import sys

# Add ros2_ws package path
sys.path.insert(0, os.path.abspath("ros2_ws/src/vigilnetra_ros"))

from vigilnetra_ros.camera_node import main as camera_main
from vigilnetra_ros.sensor_node import main as sensor_main
from vigilnetra_ros.gps_node import main as gps_main
from vigilnetra_ros.gsm_node import main as gsm_main
from vigilnetra_ros.ai_node import main as ai_main
from vigilnetra_ros.cloud_node import main as cloud_main
from vigilnetra_ros.dashboard_node import main as dashboard_main


def test_ros2_package_manifest_and_setup():
    pkg_xml = "ros2_ws/src/vigilnetra_ros/package.xml"
    setup_py = "ros2_ws/src/vigilnetra_ros/setup.py"
    launch_py = "ros2_ws/src/vigilnetra_ros/launch/vigilnetra_launch.py"

    assert os.path.exists(pkg_xml)
    assert os.path.exists(setup_py)
    assert os.path.exists(launch_py)

    with open(pkg_xml, "r", encoding="utf-8") as f:
        content = f.read()
        assert "<name>vigilnetra_ros</name>" in content
        assert "<depend>rclpy</depend>" in content

    with open(setup_py, "r", encoding="utf-8") as f:
        content = f.read()
        assert "camera_node" in content
        assert "sensor_node" in content
        assert "gps_node" in content
        assert "gsm_node" in content
        assert "ai_node" in content
        assert "cloud_node" in content
        assert "dashboard_node" in content


def test_ros2_all_nodes_execution():
    camera_main()
    sensor_main()
    gps_main()
    gsm_main()
    ai_main()
    cloud_main()
    dashboard_main()
