"""
VigilNetra IMU Sensor Interface.
Interfaces with MPU6050/LSM6DS3 6-DOF Accelerometer & Gyroscope sensors.
Calculates net G-force vector magnitude for collision/crash detection.
Includes mock generator for non-hardware / desktop development.
"""

import math
import random
import time
from app.config.settings import settings
from app.utils.geo_math import calculate_vector_magnitude_3d


class IMUSensor:
    def __init__(self):
        self.is_hardware_available = False
        self.bus = None
        self._init_sensor()

    def _init_sensor(self):
        """Attempts to initialize I2C MPU6050 hardware interface."""
        try:
            import smbus
            self.bus = smbus.SMBus(1)
            # MPU6050 Power Management register
            self.bus.write_byte_data(0x68, 0x6B, 0)
            self.is_hardware_available = True
        except Exception:
            self.is_hardware_available = False

    def read_accel_g(self) -> tuple[float, float, float, float]:
        """
        Returns (g_x, g_y, g_z, total_g_magnitude).
        If hardware is absent, generates slight vehicle vibration telemetry with random events.
        """
        if self.is_hardware_available and self.bus:
            try:
                # Read raw accelerometer data from MPU6050 registers 0x3B..0x40
                data = self.bus.read_i2c_block_data(0x68, 0x3B, 6)
                raw_x = (data[0] << 8) | data[1]
                raw_y = (data[2] << 8) | data[3]
                raw_z = (data[4] << 8) | data[5]

                # Convert two's complement
                x = raw_x - 65536 if raw_x > 32767 else raw_x
                y = raw_y - 65536 if raw_y > 32767 else raw_y
                z = raw_z - 65536 if raw_z > 32767 else raw_z

                # Sensitivity scale factor for +/- 16g range
                g_x = x / 2048.0
                g_y = y / 2048.0
                g_z = z / 2048.0
            except Exception:
                g_x, g_y, g_z = 0.05, -0.02, 1.02
        else:
            # Simulated telemetry for development
            noise_x = random.uniform(-0.08, 0.08)
            noise_y = random.uniform(-0.05, 0.05)
            noise_z = random.uniform(-0.03, 0.03)

            g_x = noise_x
            g_y = noise_y
            g_z = 1.0 + noise_z

        total_g = calculate_vector_magnitude_3d(g_x, g_y, g_z)
        return g_x, g_y, g_z, total_g

    def is_impact_detected(self, total_g: float) -> bool:
        """Determines if the total G-force exceeds the crash impact threshold."""
        return total_g >= settings.IMU_IMPACT_THRESHOLD_G
