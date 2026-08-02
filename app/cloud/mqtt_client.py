"""
VigilNetra MQTT Telemetry Client.
Publishes live vehicle telemetry packets to local or cloud MQTT brokers.
"""

import json
import logging
import threading
import time
from typing import Dict, Any
from app.config.settings import settings

logger = logging.getLogger("VigilNetra.MQTT")


class MQTTTelemetryClient:
    def __init__(self):
        self.host = settings.MQTT_BROKER_HOST
        self.port = settings.MQTT_BROKER_PORT
        self.telemetry_topic = settings.MQTT_TOPIC_TELEMETRY
        self.alerts_topic = settings.MQTT_TOPIC_ALERTS
        
        self.client = None
        self.is_connected = False
        self._init_mqtt()

    def _init_mqtt(self):
        """Initializes paho-mqtt client connection."""
        if not settings.MQTT_ENABLED:
            return

        try:
            import paho.mqtt.client as mqtt
            self.client = mqtt.Client(client_id="vigilnetra-box-publisher")
            self.client.on_connect = self._on_connect
            self.client.on_disconnect = self._on_disconnect
            
            # Non-blocking async connection attempt
            threading.Thread(target=self._connect_loop, daemon=True).start()
        except Exception as e:
            logger.warning(f"MQTT client initialization error: {e}")

    def _connect_loop(self):
        try:
            self.client.connect(self.host, self.port, keepalive=60)
            self.client.loop_start()
        except Exception as e:
            logger.info(f"MQTT broker connection pending ({self.host}:{self.port}).")

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.is_connected = True
            logger.info(f"Connected to MQTT broker at {self.host}:{self.port}")
        else:
            self.is_connected = False

    def _on_disconnect(self, client, userdata, rc):
        self.is_connected = False

    def publish_telemetry(self, telemetry_data: Dict[str, Any]) -> bool:
        """Publishes live vehicle telemetry packet."""
        if not self.is_connected or not self.client:
            return False
        try:
            payload = json.dumps(telemetry_data)
            self.client.publish(self.telemetry_topic, payload, qos=0)
            return True
        except Exception as e:
            logger.error(f"MQTT publish error: {e}")
            return False

    def publish_alert(self, alert_data: Dict[str, Any]) -> bool:
        """Publishes critical collision or SOS alert packet."""
        if not self.is_connected or not self.client:
            return False
        try:
            payload = json.dumps(alert_data)
            self.client.publish(self.alerts_topic, payload, qos=1)
            return True
        except Exception as e:
            logger.error(f"MQTT alert publish error: {e}")
            return False

    def disconnect(self):
        """Disconnects MQTT client."""
        if self.client and self.is_connected:
            self.client.loop_stop()
            self.client.disconnect()
