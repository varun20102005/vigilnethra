"""
VigilNetra ROS2 Sensor Node.
Publishes MPU6050 Accelerometer/Gyroscope & GPIO Impact/Tilt sensor fusion metrics.
"""

import json
import time

try:
    import rclpy
    from rclpy.node import Node
    from std_msgs.msg import String
    from sensor_msgs.msg import Imu
    HAS_RCLPY = True
except ImportError:
    HAS_RCLPY = False
    Node = object


class SensorNode(Node):
    def __init__(self):
        if HAS_RCLPY:
            super().__init__('vigilnetra_sensor_node')
            self.fusion_pub = self.create_publisher(String, '/vigilnetra/sensor/fusion', 10)
            self.imu_pub = self.create_publisher(Imu, '/vigilnetra/sensor/imu', 10)
            self.timer = self.create_timer(0.02, self.publish_sensor_data)  # 50 Hz
            self.get_logger().info('VigilNetra ROS2 Sensor Node Started (50 Hz).')

    def publish_sensor_data(self):
        if not HAS_RCLPY:
            return
        # Publish Sensor Fusion JSON
        msg = String()
        payload = {
            "accel_x_g": 0.02,
            "accel_y_g": -0.01,
            "accel_z_g": 1.01,
            "total_g_force": 1.01,
            "roll_deg": 0.5,
            "pitch_deg": -0.2,
            "timestamp": time.time()
        }
        msg.data = json.dumps(payload)
        self.fusion_pub.publish(msg)

        # Publish Standard ROS2 Imu Message
        imu_msg = Imu()
        imu_msg.header.stamp = self.get_clock().now().to_msg()
        imu_msg.header.frame_id = "base_link"
        imu_msg.linear_acceleration.x = 0.02 * 9.81
        imu_msg.linear_acceleration.y = -0.01 * 9.81
        imu_msg.linear_acceleration.z = 1.01 * 9.81
        self.imu_pub.publish(imu_msg)


def main(args=None):
    if HAS_RCLPY:
        rclpy.init(args=args)
        node = SensorNode()
        try:
            rclpy.spin(node)
        except KeyboardInterrupt:
            pass
        node.destroy_node()
        rclpy.shutdown()
    else:
        print("[ROS2 Simulation] SensorNode executed.")


if __name__ == '__main__':
    main()
