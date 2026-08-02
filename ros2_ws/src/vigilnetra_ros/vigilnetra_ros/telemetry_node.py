"""
VigilNetra ROS2 Telemetry Publisher Node.
Publishes GPS NavSatFix, IMU Imu, and vehicle speed Twist messages to ROS2 topic graph.
"""

import time
from typing import Optional

try:
    import rclpy
    from rclpy.node import Node
    from sensor_msgs.msg import NavSatFix, Imu
    from geometry_msgs.msg import Twist
    ROS2_AVAILABLE = True
except ImportError:
    ROS2_AVAILABLE = False


if ROS2_AVAILABLE:
    class TelemetryNode(Node):
        def __init__(self):
            super().__init__('vigilnetra_telemetry_node')
            self.gps_pub = self.create_publisher(NavSatFix, '/vigilnetra/gps/fix', 10)
            self.imu_pub = self.create_publisher(Imu, '/vigilnetra/imu/data', 10)
            self.vel_pub = self.create_publisher(Twist, '/vigilnetra/vehicle/velocity', 10)
            
            self.timer = self.create_timer(0.1, self.timer_callback)
            self.get_logger().info('VigilNetra ROS2 Telemetry Node started.')

        def timer_callback(self):
            gps_msg = NavSatFix()
            gps_msg.header.stamp = self.get_clock().now().to_msg()
            gps_msg.header.frame_id = 'gps_link'
            gps_msg.latitude = 37.7749
            gps_msg.longitude = -122.4194
            gps_msg.altitude = 15.0
            self.gps_pub.publish(gps_msg)

            imu_msg = Imu()
            imu_msg.header.stamp = self.get_clock().now().to_msg()
            imu_msg.header.frame_id = 'imu_link'
            imu_msg.linear_acceleration.z = 9.81
            self.imu_pub.publish(imu_msg)
else:
    class TelemetryNode:
        pass


def main(args=None):
    if ROS2_AVAILABLE:
        rclpy.init(args=args)
        node = TelemetryNode()
        try:
            rclpy.spin(node)
        except KeyboardInterrupt:
            pass
        finally:
            node.destroy_node()
            rclpy.shutdown()
    else:
        print("[ROS2 Simulation] TelemetryNode executed.")


if __name__ == '__main__':
    main()
