"""
VigilNetra Production ROS2 Launch File.
Launches all 7 core nodes simultaneously:
1. Camera Node
2. Sensor Fusion Node
3. GPS Node
4. GSM SOS Node
5. AI Accident Detection Node
6. Cloud Sync Node
7. Dashboard Node
"""

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package='vigilnetra_ros',
            executable='camera_node',
            name='vigilnetra_camera_node',
            output='screen',
            parameters=[{'fps': 15, 'num_cameras': 4}]
        ),
        Node(
            package='vigilnetra_ros',
            executable='sensor_node',
            name='vigilnetra_sensor_node',
            output='screen',
            parameters=[{'sampling_hz': 50}]
        ),
        Node(
            package='vigilnetra_ros',
            executable='gps_node',
            name='vigilnetra_gps_node',
            output='screen',
            parameters=[{'serial_port': '/dev/ttyACM0', 'baudrate': 9600}]
        ),
        Node(
            package='vigilnetra_ros',
            executable='gsm_node',
            name='vigilnetra_gsm_node',
            output='screen',
            parameters=[{'serial_port': '/dev/ttyUSB0'}]
        ),
        Node(
            package='vigilnetra_ros',
            executable='ai_node',
            name='vigilnetra_ai_node',
            output='screen'
        ),
        Node(
            package='vigilnetra_ros',
            executable='cloud_node',
            name='vigilnetra_cloud_node',
            output='screen'
        ),
        Node(
            package='vigilnetra_ros',
            executable='dashboard_node',
            name='vigilnetra_dashboard_node',
            output='screen',
            parameters=[{'port': 8000}]
        ),
    ])
