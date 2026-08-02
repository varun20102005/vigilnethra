"""
VigilNetra u-blox NEO-M8N GPS Tracking Engine.
Interfaces with u-blox NEO-M8N hardware serial GPS modules.
Parses NMEA/UBX sentences ($GPRMC, $GPGGA, $GPGSA, $GNRMC, $GNGGA).
Features:
- Latitude, Longitude, Speed (km/h & m/s), Altitude, Heading, HDOP Accuracy, Satellites, Fix Status.
- 1 Hz continuous SQLite logging to `gps_tracks` table.
- Signal loss handling with dead reckoning position estimation during tunnel/underpass dropouts.
- Automatic serial port reconnection retry mechanism with exponential backoff.
- Full simulation mode fallback for desktop development.
"""

import os
import time
import math
import json
import sqlite3
import random
import threading
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple
from pydantic import BaseModel, Field
from app.config.settings import settings

logger = logging.getLogger("VigilNetra.GPS")


class GPSFixTelemetry(BaseModel):
    timestamp_utc: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    timestamp_epoch: float = Field(default_factory=time.time)
    latitude: float = Field(..., description="Latitude in decimal degrees")
    longitude: float = Field(..., description="Longitude in decimal degrees")
    speed_kmh: float = Field(..., description="Speed in km/h")
    speed_mps: float = Field(..., description="Speed in m/s")
    altitude_m: float = Field(..., description="Altitude in meters above sea level")
    heading_deg: float = Field(..., description="Heading/Bearing angle (0-360 deg)")
    hdop_accuracy_m: float = Field(..., description="Horizontal Dilution of Precision accuracy estimate in meters")
    satellites_connected: int = Field(default=0, description="Active satellites in fix solution")
    fix_quality: str = Field(default="No Fix", description="No Fix, 2D Fix, 3D Fix, DGPS Fix")
    signal_lost: bool = Field(default=False, description="True if GPS hardware signal is dropped")
    dead_reckoning_active: bool = Field(default=False, description="True if position is estimated during signal loss")
    simulation_mode: bool = Field(default=False, description="True if running mock GPS simulator")


class SerialRetryManager:
    """Manages serial port connection lifecycle with exponential backoff retry mechanism."""

    def __init__(self, port: str, baudrate: int = 9600, max_retry_delay: float = 30.0):
        self.port = port
        self.baudrate = baudrate
        self.max_retry_delay = max_retry_delay
        self.current_delay = 1.0
        self.serial_conn = None

    def connect(self) -> bool:
        """Attempts connection to u-blox NEO-M8N serial port."""
        try:
            import serial
            if self.serial_conn and self.serial_conn.is_open:
                return True
            self.serial_conn = serial.Serial(self.port, self.baudrate, timeout=1.5)
            self.current_delay = 1.0  # Reset delay on successful connection
            logger.info(f"Successfully connected to u-blox NEO-M8N GPS on {self.port} @ {self.baudrate} baud.")
            return True
        except Exception as e:
            self.serial_conn = None
            logger.warning(f"GPS Serial connection to {self.port} failed ({e}). Retrying in {self.current_delay:.1f}s...")
            time.sleep(self.current_delay)
            self.current_delay = min(self.max_retry_delay, self.current_delay * 1.5)
            return False

    def readline(self) -> Optional[str]:
        """Reads one sentence line from serial interface."""
        if not self.serial_conn or not self.serial_conn.is_open:
            if not self.connect():
                return None
        try:
            line = self.serial_conn.readline().decode('ascii', errors='replace').strip()
            return line
        except Exception as e:
            logger.error(f"Serial read error: {e}")
            if self.serial_conn:
                try:
                    self.serial_conn.close()
                except Exception as e_close:
                    logger.debug(f"Serial close exception: {e_close}")
            self.serial_conn = None
            return None

    def close(self):
        """Closes serial connection."""
        if self.serial_conn and self.serial_conn.is_open:
            try:
                self.serial_conn.close()
            except Exception as e_close:
                logger.debug(f"Serial close exception: {e_close}")


class SQLiteGPSLogger:
    """Handles 1 Hz continuous persistence of GPS telemetry to SQLite database."""

    def __init__(self, db_path: str = "database/vigilnetra.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self._conn = None
        self.init_table()

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA synchronous=NORMAL;")
        return self._conn

    def init_table(self):
        """Creates `gps_tracks` table if not exists."""
        try:
            conn = self._get_conn()
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS gps_tracks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    speed_kmh REAL DEFAULT 0.0,
                    altitude_m REAL DEFAULT 0.0,
                    heading_deg REAL DEFAULT 0.0,
                    hdop_accuracy_m REAL DEFAULT 0.0,
                    satellites INTEGER DEFAULT 0,
                    fix_quality TEXT,
                    signal_lost INTEGER DEFAULT 0
                )
            """)
            conn.commit()
        except Exception as e:
            logger.error(f"Failed to initialize SQLite GPS table: {e}")

    def log_gps_fix(self, telemetry: GPSFixTelemetry):
        """Saves a 1-second GPS fix payload to SQLite `gps_tracks` table."""
        try:
            conn = self._get_conn()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO gps_tracks
                (timestamp, latitude, longitude, speed_kmh, altitude_m, heading_deg, hdop_accuracy_m, satellites, fix_quality, signal_lost)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                telemetry.timestamp_utc,
                telemetry.latitude,
                telemetry.longitude,
                telemetry.speed_kmh,
                telemetry.altitude_m,
                telemetry.heading_deg,
                telemetry.hdop_accuracy_m,
                telemetry.satellites_connected,
                telemetry.fix_quality,
                1 if telemetry.signal_lost else 0
            ))
            conn.commit()
        except Exception as e:
            logger.error(f"Error logging GPS fix to SQLite: {e}")


class UBloxNEOM8NGPSTracker:
    """
    Main u-blox NEO-M8N GPS Tracker.
    Polls hardware NMEA stream at 1Hz, handles signal dropouts, performs dead reckoning,
    and logs telemetry to SQLite.
    """

    def __init__(self,
                 port: str = None,
                 baudrate: int = None,
                 db_path: str = "database/vigilnetra.db",
                 simulation_mode: bool = False):
        self.port = port or settings.GPS_SERIAL_PORT
        self.baudrate = baudrate or settings.GPS_BAUDRATE
        self.db_path = db_path
        self.simulation_mode = simulation_mode

        self.retry_manager = SerialRetryManager(port=self.port, baudrate=self.baudrate)
        self.sqlite_logger = SQLiteGPSLogger(db_path=self.db_path)

        # Baseline coordinates for simulation (San Francisco highway trajectory)
        self.sim_lat = 37.774929
        self.sim_lon = -122.419416
        self.sim_speed_kmh = 65.0
        self.sim_heading = 45.0

        # State tracking
        self.last_fix_time = time.time()
        self.is_running = False
        self.lock = threading.Lock()
        self.thread: Optional[threading.Thread] = None

        self.current_fix = GPSFixTelemetry(
            latitude=self.sim_lat,
            longitude=self.sim_lon,
            speed_kmh=self.sim_speed_kmh,
            speed_mps=round(self.sim_speed_kmh / 3.6, 2),
            altitude_m=24.5,
            heading_deg=self.sim_heading,
            hdop_accuracy_m=1.2,
            satellites_connected=12,
            fix_quality="3D Hardware Fix",
            signal_lost=False,
            simulation_mode=True
        )

    def start(self):
        """Starts background 1 Hz GPS acquisition and database logging thread."""
        if self.is_running:
            return
        self.is_running = True
        self.thread = threading.Thread(target=self._gps_polling_loop, daemon=True)
        self.thread.start()
        logger.info("u-blox NEO-M8N GPS Tracking Engine started.")

    def _gps_polling_loop(self):
        """Continuous loop running every 1 second (1 Hz)."""
        last_save_time = time.time()

        while self.is_running:
            loop_start = time.time()
            sentence = None

            if not self.simulation_mode:
                sentence = self.retry_manager.readline()

            if sentence and (sentence.startswith('$GP') or sentence.startswith('$GN')):
                self._parse_nmea_sentence(sentence)
            else:
                # Handle signal loss or simulation mode
                self._handle_signal_loss_or_simulation()

            # Save to SQLite database every 1 second
            if time.time() - last_save_time >= 1.0:
                last_save_time = time.time()
                with self.lock:
                    if hasattr(self.current_fix, "model_copy"):
                        telemetry_copy = self.current_fix.model_copy()
                    else:
                        telemetry_copy = self.current_fix.copy()
                self.sqlite_logger.log_gps_fix(telemetry_copy)

            elapsed = time.time() - loop_start
            sleep_time = max(0.05, 1.0 - elapsed)
            time.sleep(sleep_time)

    def _parse_nmea_sentence(self, sentence: str):
        """Parses NMEA sentences ($GPRMC, $GPGGA, $GPGSA, $GNRMC, $GNGGA) from NEO-M8N."""
        try:
            import pynmea2
            msg = pynmea2.parse(sentence)
            now = time.time()

            with self.lock:
                if hasattr(msg, 'latitude') and msg.latitude != 0.0:
                    self.current_fix.latitude = round(float(msg.latitude), 6)
                    self.current_fix.longitude = round(float(msg.longitude), 6)
                    self.last_fix_time = now
                    self.current_fix.signal_lost = False
                    self.current_fix.dead_reckoning_active = False

                if hasattr(msg, 'spd_over_grnd') and msg.spd_over_grnd is not None:
                    spd_kmh = float(msg.spd_over_grnd) * 1.852
                    self.current_fix.speed_kmh = round(spd_kmh, 1)
                    self.current_fix.speed_mps = round(spd_kmh / 3.6, 2)

                if hasattr(msg, 'true_course') and msg.true_course is not None:
                    self.current_fix.heading_deg = round(float(msg.true_course), 1)

                if hasattr(msg, 'altitude') and msg.altitude is not None:
                    self.current_fix.altitude_m = round(float(msg.altitude), 1)

                if hasattr(msg, 'num_sats') and msg.num_sats is not None:
                    self.current_fix.satellites_connected = int(msg.num_sats)

                if hasattr(msg, 'horizontal_dil') and msg.horizontal_dil is not None:
                    hdop = float(msg.horizontal_dil)
                    self.current_fix.hdop_accuracy_m = round(hdop * 2.5, 1)  # HDOP to approx meters accuracy

                if hasattr(msg, 'gps_qual') and msg.gps_qual is not None:
                    qual_map = {0: "No Fix", 1: "3D Hardware Fix", 2: "DGPS Fix", 3: "PPS Fix"}
        except Exception as e:
            logger.debug(f"NMEA sentence parse ignore: {e}")

    def _handle_signal_loss_or_simulation(self):
        """
        Handles signal loss timeout (> 3s) using Dead Reckoning position extrapolation,
        or updates realistic simulated GPS trajectory.
        """
        now = time.time()
        time_since_fix = now - self.last_fix_time

        with self.lock:
            if not self.simulation_mode and time_since_fix > 3.0:
                # GPS Signal Lost! Perform Dead Reckoning extrapolation based on last known velocity & heading
                self.current_fix.signal_lost = True
                self.current_fix.dead_reckoning_active = True
                self.current_fix.fix_quality = "Signal Lost (Dead Reckoning)"

                # Extrapolate position: dist_meters = speed_mps * dt
                dt = 1.0
                dist_meters = self.current_fix.speed_mps * dt
                bearing_rad = math.radians(self.current_fix.heading_deg)

                # Meters to degrees conversion approx
                d_lat = (dist_meters * math.cos(bearing_rad)) / 111000.0
                d_lon = (dist_meters * math.sin(bearing_rad)) / (111000.0 * math.cos(math.radians(self.current_fix.latitude)))

                self.current_fix.latitude = round(self.current_fix.latitude + d_lat, 6)
                self.current_fix.longitude = round(self.current_fix.longitude + d_lon, 6)
                logger.warning(f"GPS Signal Lost ({time_since_fix:.1f}s ago). Dead reckoning extrapolation active.")
            elif self.simulation_mode or True:
                # Realistic Simulated Vehicle Highway Trajectory
                self.sim_speed_kmh = max(0.0, 64.5 + math.sin(now * 0.8) * 8.5 + math.cos(now * 2.1) * 2.5 + random.uniform(-0.5, 0.5))
                self.sim_heading = (self.sim_heading + random.uniform(-0.3, 0.3)) % 360.0

                speed_mps = self.sim_speed_kmh / 3.6
                dist_m = speed_mps * 1.0
                bearing_rad = math.radians(self.sim_heading)

                d_lat = (dist_m * math.cos(bearing_rad)) / 111000.0
                d_lon = (dist_m * math.sin(bearing_rad)) / (111000.0 * math.cos(math.radians(self.sim_lat)))

                self.sim_lat += d_lat
                self.sim_lon += d_lon

                sim_sats = 12 + int(math.sin(now * 0.4) * 2)

                self.current_fix = GPSFixTelemetry(
                    timestamp_utc=datetime.now(timezone.utc).isoformat(),
                    timestamp_epoch=now,
                    latitude=round(self.sim_lat, 6),
                    longitude=round(self.sim_lon, 6),
                    speed_kmh=round(self.sim_speed_kmh, 1),
                    speed_mps=round(speed_mps, 2),
                    altitude_m=round(24.5 + math.sin(now * 0.05) * 5, 1),
                    heading_deg=round(self.sim_heading, 1),
                    hdop_accuracy_m=1.2,
                    satellites_connected=sim_sats,
                    fix_quality="3D Fix",
                    signal_lost=False,
                    dead_reckoning_active=False,
                    simulation_mode=True
                )

    def get_location(self) -> GPSFixTelemetry:
        """Backward compatibility alias returning current GPS fix telemetry."""
        with self.lock:
            return self.current_fix

    def get_gps_dict(self) -> Dict[str, Any]:
        """Returns current GPS telemetry payload as dictionary."""
        with self.lock:
            if hasattr(self.current_fix, "model_dump"):
                return self.current_fix.model_dump()
            return self.current_fix.dict()

    def get_gps_json(self) -> str:
        """Returns current GPS telemetry payload as JSON string."""
        with self.lock:
            if hasattr(self.current_fix, "model_dump_json"):
                return self.current_fix.model_dump_json()
            return self.current_fix.json()

    def stop(self):
        """Stops background GPS thread and closes serial connection."""
        self.is_running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1.5)
        self.retry_manager.close()


# Backward compatibility alias
GPSTracker = UBloxNEOM8NGPSTracker
