"""
VigilNetra ROS2 Camera Node.
Publishes multi-camera frame status and timestamped video telematics.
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


class CameraNode(Node):
    def __init__(self):
        if HAS_RCLPY:
            super().__init__('vigilnetra_camera_node')
            self.publisher_ = self.create_publisher(String, '/vigilnetra/camera/status', 10)
            self.timer = self.create_timer(1.0, self.timer_callback)
            self.get_logger().info('VigilNetra ROS2 Camera Node Started.')

    def timer_callback(self):
        if not HAS_RCLPY:
            return
        msg = String()
        payload = {
            "node": "camera_node",
            "active_cameras": 4,
            "fps": 15,
            "buffer_status": "RING_BUFFER_RECORDING",
            "timestamp": time.time()
        }
        msg.data = json.dumps(payload)
        self.publisher_.publish(msg)


def main(args=None):
    if HAS_RCLPY:
        rclpy.init(args=args)
        node = CameraNode()
        try:
            rclpy.spin(node)
        except KeyboardInterrupt:
            pass
        node.destroy_node()
        rclpy.shutdown()
    else:
        print("[ROS2 Simulation] CameraNode executed.")


if __name__ == '__main__':
    main()
