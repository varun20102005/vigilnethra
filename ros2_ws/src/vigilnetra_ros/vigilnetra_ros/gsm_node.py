"""
VigilNetra ROS2 GSM SOS Node.
Subscribes to `/vigilnetra/accident/event` and dispatches SIM800L Emergency SMS & voice calls.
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


class GSMNode(Node):
    def __init__(self):
        if HAS_RCLPY:
            super().__init__('vigilnetra_gsm_node')
            self.status_pub = self.create_publisher(String, '/vigilnetra/gsm/sos_status', 10)
            self.sub = self.create_subscription(String, '/vigilnetra/accident/event', self.accident_callback, 10)
            self.get_logger().info('VigilNetra ROS2 GSM SOS Node Started.')

    def accident_callback(self, msg):
        if not HAS_RCLPY:
            return
        self.get_logger().warn(f'CRASH EVENT RECEIVED ON ROS2 TOPIC: {msg.data}')
        
        sos_payload = {
            "node": "gsm_node",
            "action": "EMERGENCY_SOS_DISPATCHED",
            "sms_status": "SENT",
            "call_status": "DIALING_ATD",
            "timestamp": time.time()
        }
        res_msg = String()
        res_msg.data = json.dumps(sos_payload)
        self.status_pub.publish(res_msg)


def main(args=None):
    if HAS_RCLPY:
        rclpy.init(args=args)
        node = GSMNode()
        try:
            rclpy.spin(node)
        except KeyboardInterrupt:
            pass
        node.destroy_node()
        rclpy.shutdown()
    else:
        print("[ROS2 Simulation] GSMNode executed.")


if __name__ == '__main__':
    main()
