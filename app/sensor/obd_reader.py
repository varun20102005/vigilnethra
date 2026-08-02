"""
VigilNetra OBD-II & CAN Bus Interface.
Queries OBD-II PID parameters (Speed, RPM, Coolant Temp, Fuel Level).
Includes fallback mock engine telematics generator.
"""

import random
import time
import logging
from typing import Dict, Any

logger = logging.getLogger("VigilNetra.OBDReader")


class OBDReader:
    def __init__(self, port: str = None):
        self.port = port
        self.connection = None
        self.is_connected = False
        self._init_obd()

    def _init_obd(self):
        """Attempts connection to vehicle ELM327 / OBD-II Bluetooth/Serial adapter."""
        try:
            import obd
            if self.port:
                self.connection = obd.OBD(self.port)
            else:
                self.connection = obd.Async()
            self.is_connected = self.connection.is_connected()
        except Exception:
            self.is_connected = False

    def read_metrics(self) -> Dict[str, Any]:
        """Returns OBD-II telematics parameters dict."""
        if self.is_connected and self.connection:
            try:
                import obd
                speed_res = self.connection.query(obd.commands.SPEED)
                rpm_res = self.connection.query(obd.commands.RPM)
                temp_res = self.connection.query(obd.commands.COOLANT_TEMP)
                fuel_res = self.connection.query(obd.commands.FUEL_LEVEL)

                return {
                    "speed_obd_kmh": float(speed_res.value.magnitude) if not speed_res.is_null() else 0.0,
                    "rpm": int(rpm_res.value.magnitude) if not rpm_res.is_null() else 0,
                    "coolant_temp_c": float(temp_res.value.magnitude) if not temp_res.is_null() else 85.0,
                    "fuel_level_percent": float(fuel_res.value.magnitude) if not fuel_res.is_null() else 75.0,
                }
            except Exception as e:
                logger.warning(f"OBD-II metric query exception ({e}), returning vehicle telematics snapshot.")

        # Simulated OBD telematics
        t = time.time()
        sim_speed = max(0.0, 60.0 + 15.0 * random.uniform(-0.5, 0.5))
        sim_rpm = int(1800 + sim_speed * 25 + random.randint(-50, 50))
        sim_temp = 88.0 + random.uniform(-0.5, 0.5)
        sim_fuel = 78.5

        return {
            "speed_obd_kmh": round(sim_speed, 1),
            "rpm": sim_rpm,
            "coolant_temp_c": round(sim_temp, 1),
            "fuel_level_percent": sim_fuel
        }
