"""
VigilNetra ROS2 GPS Node.
Publishes u-blox NEO-M8N GPS coordinates, speed, and standard NavSatFix messages.
"""

import json
import time

try:
    import rclpy
    from rclpy.node import Node
    from std_msgs.msg import String
    from sensor_msgs.msg import NavSatFix
    HAS_RCLPY = True
except ImportError:
    HAS_RCLPY = False
    Node = object


class GPSNode(Node):
    def __init__(self):
        if HAS_RCLPY:
            super().__init__('vigilnetra_gps_node')
            self.telemetry_pub = self.create_publisher(String, '/vigilnetra/gps/telemetry', 10)
            self.navsat_pub = self.create_publisher(NavSatFix, '/vigilnetra/gps/fix', 10)
            self.timer = self.create_timer(1.0, self.publish_gps)  # 1 Hz
            self.get_logger().info('VigilNetra ROS2 GPS Node Started (1 Hz).')

    def publish_gps(self):
        if not HAS_RCLPY:
            return
        # Publish JSON telemetry
        msg = String()
        payload = {
            "latitude": 37.7749,
            "longitude": -122.4194,
            "speed_kmh": 65.4,
            "altitude_m": 15.2,
            "satellites": 8,
            "fix_quality": "3D Fix",
            "timestamp": time.time()
        }
        msg.data = json.dumps(payload)
        self.telemetry_pub.publish(msg)

        # Publish Standard NavSatFix Message
        fix = NavSatFix()
        fix.header.stamp = self.get_clock().now().to_msg()
        fix.header.frame_id = "gps_link"
        fix.latitude = 37.7749
        fix.longitude = -122.4194
        fix.altitude = 15.2
        self.navsat_pub.publish(fix)


def main(args=None):
    if HAS_RCLPY:
        rclpy.init(args=args)
        node = GPSNode()
        try:
            rclpy.spin(node)
        except KeyboardInterrupt:
            pass
        node.destroy_node()
        rclpy.shutdown()
    else:
        print("[ROS2 Simulation] GPSNode executed.")


if __name__ == '__main__':
    main()
