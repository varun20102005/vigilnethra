"""
VigilNetra Sensor Fusion Module.
Interfaces with MPU6050 (Accelerometer + Gyroscope), Impact Pin, and Tilt Sensor on Raspberry Pi GPIO.
Applies Exponential Moving Average (EMA) & Complementary Filter noise reduction.
Detects: Collision, Roll Over, Vehicle Flip, Hard Brake, and Sudden Acceleration.
Supports full simulation mode for desktop testing without hardware attached.
"""

import math
import time
import json
import random
import threading
import logging
from typing import Dict, Any, Tuple, Optional
from pydantic import BaseModel, Field
from app.utils.geo_math import calculate_vector_magnitude_3d

logger = logging.getLogger("VigilNetra.SensorFusion")


class SensorFusionTelemetry(BaseModel):
    timestamp: float = Field(default_factory=time.time)
    accel_x_g: float = Field(..., description="Filtered X Acceleration in Gs")
    accel_y_g: float = Field(..., description="Filtered Y Acceleration in Gs")
    accel_z_g: float = Field(..., description="Filtered Z Acceleration in Gs")
    total_g_force: float = Field(..., description="Combined G-force magnitude")
    gyro_x_dps: float = Field(..., description="Gyro Roll rate in deg/s")
    gyro_y_dps: float = Field(..., description="Gyro Pitch rate in deg/s")
    gyro_z_dps: float = Field(..., description="Gyro Yaw rate in deg/s")
    roll_deg: float = Field(..., description="Complementary filter Roll angle in degrees")
    pitch_deg: float = Field(..., description="Complementary filter Pitch angle in degrees")
    impact_gpio_triggered: bool = Field(default=False, description="Physical Impact Switch State")
    tilt_gpio_triggered: bool = Field(default=False, description="Physical Tilt Switch State")
    event_collision: bool = Field(default=False, description="Collision Impact Detected")
    event_rollover: bool = Field(default=False, description="Vehicle Roll Over Detected")
    event_vehicle_flip: bool = Field(default=False, description="Vehicle Inverted/Flipped")
    event_hard_brake: bool = Field(default=False, description="Hard Braking Event")
    event_sudden_accel: bool = Field(default=False, description="Sudden Acceleration Event")
    simulation_mode: bool = Field(default=False, description="True if running mock physics simulator")


class MPU6050HardwareDriver:
    """I2C Driver for MPU6050 Accelerometer (0x3B..0x40) & Gyroscope (0x43..0x48)."""

    def __init__(self, i2c_bus: int = 1, address: int = 0x68):
        self.bus_num = i2c_bus
        self.address = address
        self.bus = None
        self.available = False
        self._init_i2c()

    def _init_i2c(self):
        try:
            import smbus2
            self.bus = smbus2.SMBus(self.bus_num)
            # Wake up MPU6050 from sleep mode (Register 0x6B)
            self.bus.write_byte_data(self.address, 0x6B, 0x00)
            # Set Accel range to +/- 8g (Register 0x1C)
            self.bus.write_byte_data(self.address, 0x1C, 0x10)
            # Set Gyro range to +/- 500 deg/s (Register 0x1B)
            self.bus.write_byte_data(self.address, 0x1B, 0x08)
            self.available = True
            logger.info(f"MPU6050 initialized on I2C bus {self.bus_num} address {hex(self.address)}")
        except Exception as e:
            self.available = False
            logger.info(f"MPU6050 hardware not detected ({e}). Using simulation mode.")

    def read_raw_data(self) -> Tuple[float, float, float, float, float, float]:
        """Returns (accel_x_g, accel_y_g, accel_z_g, gyro_x_dps, gyro_y_dps, gyro_z_dps)."""
        if not self.available or not self.bus:
            return 0.0, 0.0, 1.0, 0.0, 0.0, 0.0

        try:
            data = self.bus.read_i2c_block_data(self.address, 0x3B, 14)

            def _to_int16(high, low):
                val = (int(high) << 8) | int(low)
                return val - 65536 if val > 32767 else val

            ax_raw = _to_int16(data[0], data[1])
            ay_raw = _to_int16(data[2], data[3])
            az_raw = _to_int16(data[4], data[5])

            gx_raw = _to_int16(data[8], data[9])
            gy_raw = _to_int16(data[10], data[11])
            gz_raw = _to_int16(data[12], data[13])

            ax_g = ax_raw / 4096.0
            ay_g = ay_raw / 4096.0
            az_g = az_raw / 4096.0

            gx_dps = gx_raw / 65.5
            gy_dps = gy_raw / 65.5
            gz_dps = gz_raw / 65.5

            return ax_g, ay_g, az_g, gx_dps, gy_dps, gz_dps
        except Exception as e:
            logger.error(f"MPU6050 read error: {e}")
            return 0.0, 0.0, 1.0, 0.0, 0.0, 0.0


class SensorFusionEngine:
    """
    Sensor Fusion Engine combining MPU6050 + GPIO Impact & Tilt switches.
    Applies EMA low-pass filtering and Complementary Filter orientation estimation.
    Performs event detection (Collision, Rollover, Flip, Hard Brake, Sudden Acceleration).
    """

    def __init__(self,
                 impact_pin: int = 22,
                 tilt_pin: int = 23,
                 ema_alpha: float = 0.25,
                 complementary_gamma: float = 0.96,
                 collision_g_threshold: float = 3.5,
                 simulation_mode: bool = False):
        self.impact_pin = impact_pin
        self.tilt_pin = tilt_pin
        self.alpha = ema_alpha
        self._alpha_inv = 1.0 - ema_alpha
        self.gamma = complementary_gamma
        self._gamma_inv = 1.0 - complementary_gamma
        self.collision_g_threshold = collision_g_threshold
        self.simulation_mode = simulation_mode

        self.mpu = MPU6050HardwareDriver()
        if not self.mpu.available:
            self.simulation_mode = True

        self.is_rpi_gpio = False
        self._init_gpio()

        # EMA Filter State
        self.filt_ax = 0.0
        self.filt_ay = 0.0
        self.filt_az = 1.0
        self.filt_gx = 0.0
        self.filt_gy = 0.0
        self.filt_gz = 0.0

        # Forced impact override for testing
        self.forced_impact_counter = 0

        # Complementary Filter Angle State
        self.roll_angle = 0.0
        self.pitch_angle = 0.0
        self.last_update_time = time.time()

        # Background Reading Thread
        self.is_running = False
        self.lock = threading.Lock()
        self._telemetry_dict: Dict[str, Any] = {
            "timestamp": time.time(),
            "accel_x_g": 0.0, "accel_y_g": 0.0, "accel_z_g": 1.0,
            "total_g_force": 1.0,
            "gyro_x_dps": 0.0, "gyro_y_dps": 0.0, "gyro_z_dps": 0.0,
            "roll_deg": 0.0, "pitch_deg": 0.0,
            "impact_gpio_triggered": False, "tilt_gpio_triggered": False,
            "event_collision": False, "event_rollover": False, "event_vehicle_flip": False,
            "event_hard_brake": False, "event_sudden_accel": False,
            "simulation_mode": self.simulation_mode,
        }
        self.latest_telemetry = SensorFusionTelemetry(
            accel_x_g=0.0, accel_y_g=0.0, accel_z_g=1.0, total_g_force=1.0,
            gyro_x_dps=0.0, gyro_y_dps=0.0, gyro_z_dps=0.0,
            roll_deg=0.0, pitch_deg=0.0, simulation_mode=self.simulation_mode
        )
        self.thread: Optional[threading.Thread] = None

    def _init_gpio(self):
        """Initializes RPi.GPIO pins for Impact and Tilt sensors."""
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.impact_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.setup(self.tilt_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            self.is_rpi_gpio = True
        except Exception:
            self.is_rpi_gpio = False

    def start(self):
        """Starts continuous sensor fusion background reading loop."""
        if self.is_running:
            return
        self.is_running = True
        self.thread = threading.Thread(target=self._fusion_loop, daemon=True)
        self.thread.start()
        logger.info("Sensor Fusion Engine started.")

    def _fusion_loop(self):
        """50Hz (20ms) continuous sensor sampling, filtering, and event detection loop."""
        alpha = self.alpha
        alpha_inv = self._alpha_inv
        gamma = self.gamma
        gamma_inv = self._gamma_inv
        _sqrt = math.sqrt
        _atan2 = math.atan2
        _degrees = math.degrees

        while self.is_running:
            now = time.time()
            dt = max(0.001, now - self.last_update_time)
            self.last_update_time = now

            # Step 1: Read raw sensor inputs
            if self.forced_impact_counter > 0:
                self.forced_impact_counter -= 1
                ax_raw, ay_raw, az_raw = self.filt_ax, self.filt_ay, self.filt_az
                gx_raw, gy_raw, gz_raw = 10.0, 10.0, 10.0
                impact_gpio, tilt_gpio = True, False
            elif self.simulation_mode:
                ax_raw, ay_raw, az_raw, gx_raw, gy_raw, gz_raw, impact_gpio, tilt_gpio = self._generate_simulated_physics()
            else:
                ax_raw, ay_raw, az_raw, gx_raw, gy_raw, gz_raw = self.mpu.read_raw_data()
                impact_gpio, tilt_gpio = self._read_gpio_sensors()

            # Step 2: Exponential Moving Average (EMA) Noise Filter
            fax = alpha * ax_raw + alpha_inv * self.filt_ax
            fay = alpha * ay_raw + alpha_inv * self.filt_ay
            faz = alpha * az_raw + alpha_inv * self.filt_az

            fgx = alpha * gx_raw + alpha_inv * self.filt_gx
            fgy = alpha * gy_raw + alpha_inv * self.filt_gy
            fgz = alpha * gz_raw + alpha_inv * self.filt_gz

            self.filt_ax = fax
            self.filt_ay = fay
            self.filt_az = faz
            self.filt_gx = fgx
            self.filt_gy = fgy
            self.filt_gz = fgz

            # Step 3: Total G-Force Vector Magnitude (inlined math.sqrt)
            total_g = _sqrt(fax * fax + fay * fay + faz * faz)

            # Step 4: Complementary Filter for Pitch and Roll Angles
            accel_pitch = _degrees(_atan2(fax, _sqrt(fay * fay + faz * faz)))
            accel_roll = _degrees(_atan2(fay, faz))

            self.pitch_angle = gamma * (self.pitch_angle + fgy * dt) + gamma_inv * accel_pitch
            self.roll_angle = gamma * (self.roll_angle + fgx * dt) + gamma_inv * accel_roll

            # Step 5: Vehicle Event Detection Logic
            event_collision = (total_g >= self.collision_g_threshold) or impact_gpio
            event_rollover = (abs(self.roll_angle) > 50.0 or abs(self.pitch_angle) > 50.0)
            event_vehicle_flip = (faz < -0.5) or (abs(self.roll_angle) > 120.0) or tilt_gpio
            event_hard_brake = (fax < -0.45)
            event_sudden_accel = (fax > 0.40)

            d = self._telemetry_dict
            d["timestamp"] = now
            d["accel_x_g"] = round(fax, 3)
            d["accel_y_g"] = round(fay, 3)
            d["accel_z_g"] = round(faz, 3)
            d["total_g_force"] = round(total_g, 3)
            d["gyro_x_dps"] = round(fgx, 2)
            d["gyro_y_dps"] = round(fgy, 2)
            d["gyro_z_dps"] = round(fgz, 2)
            d["roll_deg"] = round(self.roll_angle, 1)
            d["pitch_deg"] = round(self.pitch_angle, 1)
            d["impact_gpio_triggered"] = impact_gpio
            d["tilt_gpio_triggered"] = tilt_gpio
            d["event_collision"] = event_collision
            d["event_rollover"] = event_rollover
            d["event_vehicle_flip"] = event_vehicle_flip
            d["event_hard_brake"] = event_hard_brake
            d["event_sudden_accel"] = event_sudden_accel
            d["simulation_mode"] = self.simulation_mode

            with self.lock:
                self.latest_telemetry = SensorFusionTelemetry(**d)

            time.sleep(0.02)  # 50Hz sample rate

    def _read_gpio_sensors(self) -> Tuple[bool, bool]:
        """Reads hardware impact switch & tilt switch GPIO pins."""
        if not self.is_rpi_gpio:
            return False, False
        try:
            import RPi.GPIO as GPIO
            impact = GPIO.input(self.impact_pin) == GPIO.LOW
            tilt = GPIO.input(self.tilt_pin) == GPIO.LOW
            return impact, tilt
        except Exception:
            return False, False

    def _generate_simulated_physics(self) -> Tuple[float, float, float, float, float, float, bool, bool]:
        """Generates realistic vehicle trajectory noise and continuous lively road maneuvers."""
        t = time.time()
        # Lively road vibrations, acceleration/deceleration, and cornering lateral G-force
        ax = math.sin(t * 0.8) * 0.15 + random.uniform(-0.06, 0.06)
        ay = math.cos(t * 1.2) * 0.12 + random.uniform(-0.04, 0.04)
        az = 1.0 + math.sin(t * 3.5) * 0.08 + random.uniform(-0.05, 0.05)

        gx = math.sin(t * 1.5) * 2.5 + random.uniform(-0.8, 0.8)
        gy = math.cos(t * 1.1) * 2.0 + random.uniform(-0.6, 0.6)
        gz = math.sin(t * 0.9) * 1.8 + random.uniform(-0.5, 0.5)

        impact_pin = False
        tilt_pin = False

        return ax, ay, az, gx, gy, gz, impact_pin, tilt_pin

        cycle = int(t) % 30
        if 8 <= cycle <= 10:
            ax = -0.55
        elif 18 <= cycle <= 20:
            ax = 0.48
        elif 28 <= cycle <= 29:
            ay = 0.40
            gx = 25.0

        return ax, ay, az, gx, gy, gz, impact_pin, tilt_pin

    def trigger_simulated_collision(self, ax: Optional[float] = None, ay: Optional[float] = None, az: Optional[float] = None, rollover: bool = False):
        """Forces a simulated crash impact event with random or customized G-forces for testing black box recording."""
        import random
        with self.lock:
            if ax is None:
                profile = random.choice([
                    {"ax": 2.2, "ay": 1.2, "az": 0.8},
                    {"ax": 4.5, "ay": 2.5, "az": 0.5},
                    {"ax": 7.2, "ay": 4.0, "az": 0.3},
                    {"ax": 11.5, "ay": 6.2, "az": -0.5, "rollover": True}
                ])
                ax = profile["ax"]
                ay = profile["ay"]
                az = profile["az"]
                if profile.get("rollover"):
                    rollover = True

            self.filt_ax = ax
            self.filt_ay = ay if ay is not None else 2.5
            self.filt_az = az if az is not None else 0.5
            if rollover:
                self.roll_angle = 65.0
            self.forced_impact_counter = 30  # Sustain for 30 frames

    def play_physical_dataset(self, file_path: str) -> Dict[str, Any]:
        """Loads and processes a physical dataset file, updating telemetry state."""
        from app.dataset.physical_dataset_loader import PhysicalDatasetLoader
        dataset = PhysicalDatasetLoader.load_dataset(file_path)
        last_rec = None
        for rec in dataset.records:
            with self.lock:
                self.filt_ax = rec.accel_x_g
                self.filt_ay = rec.accel_y_g
                self.filt_az = rec.accel_z_g
                self.filt_gx = rec.gyro_x_dps
                self.filt_gy = rec.gyro_y_dps
                self.filt_gz = rec.gyro_z_dps
                self.roll_angle = rec.roll_deg
                self.pitch_angle = rec.pitch_deg
                self._telemetry_dict.update({
                    "timestamp": rec.timestamp,
                    "accel_x_g": rec.accel_x_g,
                    "accel_y_g": rec.accel_y_g,
                    "accel_z_g": rec.accel_z_g,
                    "total_g_force": rec.total_g_force,
                    "gyro_x_dps": rec.gyro_x_dps,
                    "gyro_y_dps": rec.gyro_y_dps,
                    "gyro_z_dps": rec.gyro_z_dps,
                    "roll_deg": rec.roll_deg,
                    "pitch_deg": rec.pitch_deg,
                    "impact_gpio_triggered": rec.impact_gpio_triggered,
                    "tilt_gpio_triggered": rec.tilt_gpio_triggered,
                    "event_collision": (rec.total_g_force >= self.collision_g_threshold) or rec.impact_gpio_triggered,
                    "event_rollover": (abs(rec.roll_deg) > 50.0 or abs(rec.pitch_deg) > 50.0),
                    "event_vehicle_flip": (rec.accel_z_g < -0.5) or (abs(rec.roll_deg) > 120.0) or rec.tilt_gpio_triggered,
                })
                self.latest_telemetry = SensorFusionTelemetry(**self._telemetry_dict)
            last_rec = rec
        return self.get_telemetry_dict()

    def get_telemetry_dict(self) -> Dict[str, Any]:
        """Returns current sensor fusion telemetry dict."""
        with self.lock:
            return dict(self._telemetry_dict)

    def get_telemetry_json(self) -> str:
        """Returns current sensor fusion telemetry as JSON string."""
        with self.lock:
            if hasattr(self.latest_telemetry, "model_dump_json"):
                return self.latest_telemetry.model_dump_json()
            return self.latest_telemetry.json()

    def stop(self):
        """Stops sensor fusion thread."""
        self.is_running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.0)

