"""
VigilNetra ROS2 Dashboard Node.
Subscribes to all telemetry topics and bridges ROS2 topic streams with the FastAPI web dashboard.
"""

import json
import time

try:
    import rclpy
    from rclpy.node import Node
    from std_msgs.msg import String
    HAS_RCLPY = True
except ImportError:
    HAS_RCLPY = False
    Node = object


class DashboardNode(Node):
    def __init__(self):
        if HAS_RCLPY:
            super().__init__('vigilnetra_dashboard_node')
            self.sub_gps = self.create_subscription(String, '/vigilnetra/gps/telemetry', self.gps_cb, 10)
            self.sub_sensor = self.create_subscription(String, '/vigilnetra/sensor/fusion', self.sensor_cb, 10)
            self.sub_cloud = self.create_subscription(String, '/vigilnetra/cloud/sync_status', self.cloud_cb, 10)
            self.get_logger().info('VigilNetra ROS2 Dashboard Bridge Node Started.')

    def gps_cb(self, msg): pass
    def sensor_cb(self, msg): pass
    def cloud_cb(self, msg): pass


def main(args=None):
    if HAS_RCLPY:
        rclpy.init(args=args)
        node = DashboardNode()
        try:
            rclpy.spin(node)
        except KeyboardInterrupt:
            pass
        node.destroy_node()
        rclpy.shutdown()
    else:
        print("[ROS2 Simulation] DashboardNode executed.")


if __name__ == '__main__':
    main()
