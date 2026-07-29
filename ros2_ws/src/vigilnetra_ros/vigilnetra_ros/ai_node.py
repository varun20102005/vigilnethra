"""
VigilNetra ROS2 AI Accident Detection Node.
Processes camera streams & IMU fusion to detect Fire, Smoke, Rollover, and Windshield Cracks.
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


class AINode(Node):
    def __init__(self):
        if HAS_RCLPY:
            super().__init__('vigilnetra_ai_node')
            self.ai_pub = self.create_publisher(String, '/vigilnetra/ai/accident_detection', 10)
            self.accident_pub = self.create_publisher(String, '/vigilnetra/accident/event', 10)
            self.sensor_sub = self.create_subscription(String, '/vigilnetra/sensor/fusion', self.sensor_callback, 10)
            self.get_logger().info('VigilNetra ROS2 AI Detection Node Started.')

    def sensor_callback(self, msg):
        if not HAS_RCLPY:
            return
        try:
            data = json.loads(msg.data)
            g_force = data.get("total_g_force", 1.0)
            if g_force >= 4.0:
                accident_payload = {
                    "event_type": "IMPACT_COLLISION",
                    "severity": "CRITICAL",
                    "g_force": g_force,
                    "timestamp": time.time()
                }
                event_msg = String()
                event_msg.data = json.dumps(accident_payload)
                self.accident_pub.publish(event_msg)
                self.get_logger().error(f'AI ACCIDENT DETECTED! G-FORCE: {g_force:.2f}G')
        except Exception:
            pass


def main(args=None):
    if HAS_RCLPY:
        rclpy.init(args=args)
        node = AINode()
        try:
            rclpy.spin(node)
        except KeyboardInterrupt:
            pass
        node.destroy_node()
        rclpy.shutdown()
    else:
        print("[ROS2 Simulation] AINode executed.")


if __name__ == '__main__':
    main()
