"""
VigilNetra SQLAlchemy ORM Database Schemas.
Tables:
1. Vehicle (vehicles)
2. Driver (drivers)
3. Trips (trips)
4. SensorData (sensor_data)
5. Accidents (accidents)
6. GPSLogs (gps_logs)
7. Videos (videos)
8. Reports (reports)

Auto timestamping on creation (created_at) and modification (updated_at).
"""

from datetime import datetime
from typing import Dict, Any

try:
    from sqlalchemy import (
        Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text
    )
    from sqlalchemy.orm import declarative_base, relationship
    Base = declarative_base()
    HAS_SQLALCHEMY = True
except ImportError:
    Base = object
    HAS_SQLALCHEMY = False


if HAS_SQLALCHEMY:
    class Vehicle(Base):
        __tablename__ = "vehicles"

        id = Column(Integer, primary_key=True, autoincrement=True)
        vehicle_id = Column(String(64), unique=True, index=True, nullable=False)
        vin = Column(String(64), nullable=True)
        make = Column(String(32), default="Toyota")
        model = Column(String(32), default="RAV4")
        year = Column(Integer, default=2024)
        license_plate = Column(String(32), nullable=True)
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
        updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

        def to_dict(self) -> Dict[str, Any]:
            return {
                "id": self.id,
                "vehicle_id": self.vehicle_id,
                "vin": self.vin,
                "make": self.make,
                "model": self.model,
                "year": self.year,
                "license_plate": self.license_plate,
                "created_at": self.created_at.isoformat() if self.created_at else None,
                "updated_at": self.updated_at.isoformat() if self.updated_at else None
            }

    class Driver(Base):
        __tablename__ = "drivers"

        id = Column(Integer, primary_key=True, autoincrement=True)
        driver_id = Column(String(64), unique=True, index=True, nullable=False)
        full_name = Column(String(128), nullable=False)
        license_number = Column(String(64), nullable=True)
        emergency_phone = Column(String(32), nullable=True)
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
        updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

        def to_dict(self) -> Dict[str, Any]:
            return {
                "id": self.id,
                "driver_id": self.driver_id,
                "full_name": self.full_name,
                "license_number": self.license_number,
                "emergency_phone": self.emergency_phone,
                "created_at": self.created_at.isoformat() if self.created_at else None,
                "updated_at": self.updated_at.isoformat() if self.updated_at else None
            }

    class Trip(Base):
        __tablename__ = "trips"

        id = Column(Integer, primary_key=True, autoincrement=True)
        trip_id = Column(String(64), unique=True, index=True, nullable=False)
        vehicle_id = Column(String(64), ForeignKey("vehicles.vehicle_id"), nullable=False)
        driver_id = Column(String(64), ForeignKey("drivers.driver_id"), nullable=False)
        start_time = Column(DateTime, default=datetime.utcnow, nullable=False)
        end_time = Column(DateTime, nullable=True)
        start_latitude = Column(Float, default=0.0)
        start_longitude = Column(Float, default=0.0)
        end_latitude = Column(Float, default=0.0)
        end_longitude = Column(Float, default=0.0)
        total_distance_km = Column(Float, default=0.0)
        max_speed_kmh = Column(Float, default=0.0)
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

        def to_dict(self) -> Dict[str, Any]:
            return {
                "id": self.id,
                "trip_id": self.trip_id,
                "vehicle_id": self.vehicle_id,
                "driver_id": self.driver_id,
                "start_time": self.start_time.isoformat() if self.start_time else None,
                "end_time": self.end_time.isoformat() if self.end_time else None,
                "total_distance_km": self.total_distance_km,
                "max_speed_kmh": self.max_speed_kmh,
                "created_at": self.created_at.isoformat() if self.created_at else None
            }

    class SensorDataLog(Base):
        __tablename__ = "sensor_data"

        id = Column(Integer, primary_key=True, autoincrement=True)
        trip_id = Column(String(64), ForeignKey("trips.trip_id"), nullable=True)
        timestamp = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)
        speed_obd_kmh = Column(Float, default=0.0)
        rpm = Column(Integer, default=0)
        coolant_temp_c = Column(Float, default=85.0)
        fuel_level_percent = Column(Float, default=75.0)
        accel_x_g = Column(Float, default=0.0)
        accel_y_g = Column(Float, default=0.0)
        accel_z_g = Column(Float, default=1.0)
        total_g_force = Column(Float, default=1.0)
        roll_deg = Column(Float, default=0.0)
        pitch_deg = Column(Float, default=0.0)

        def to_dict(self) -> Dict[str, Any]:
            return {
                "id": self.id,
                "trip_id": self.trip_id,
                "timestamp": self.timestamp.isoformat() if self.timestamp else None,
                "speed_obd_kmh": self.speed_obd_kmh,
                "rpm": self.rpm,
                "coolant_temp_c": self.coolant_temp_c,
                "fuel_level_percent": self.fuel_level_percent,
                "accel_x_g": self.accel_x_g,
                "accel_y_g": self.accel_y_g,
                "accel_z_g": self.accel_z_g,
                "total_g_force": self.total_g_force,
                "roll_deg": self.roll_deg,
                "pitch_deg": self.pitch_deg
            }

    class AccidentRecord(Base):
        __tablename__ = "accidents"

        id = Column(Integer, primary_key=True, autoincrement=True)
        accident_id = Column(String(64), unique=True, index=True, nullable=False)
        event_id = Column(String(64), nullable=False)
        trip_id = Column(String(64), ForeignKey("trips.trip_id"), nullable=True)
        timestamp = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)
        severity_level = Column(String(16), default="HIGH")
        max_g_force = Column(Float, default=0.0)
        latitude = Column(Float, nullable=False)
        longitude = Column(Float, nullable=False)
        speed_kmh = Column(Float, default=0.0)
        fire_detected = Column(Boolean, default=False)
        rollover_detected = Column(Boolean, default=False)
        crack_detected = Column(Boolean, default=False)
        report_path = Column(String(256), nullable=True)
        cloud_synced = Column(Boolean, default=False)
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

        def to_dict(self) -> Dict[str, Any]:
            return {
                "id": self.id,
                "accident_id": self.accident_id,
                "event_id": self.event_id,
                "trip_id": self.trip_id,
                "timestamp": self.timestamp.isoformat() if self.timestamp else None,
                "severity_level": self.severity_level,
                "max_g_force": self.max_g_force,
                "latitude": self.latitude,
                "longitude": self.longitude,
                "speed_kmh": self.speed_kmh,
                "fire_detected": self.fire_detected,
                "rollover_detected": self.rollover_detected,
                "crack_detected": self.crack_detected,
                "report_path": self.report_path,
                "video_clip_path": getattr(self, "video_clip_path", "reports/clips/cam_1.mp4"),
                "cloud_synced": self.cloud_synced,
                "created_at": self.created_at.isoformat() if self.created_at else None
            }

    class GPSLog(Base):
        __tablename__ = "gps_logs"

        id = Column(Integer, primary_key=True, autoincrement=True)
        trip_id = Column(String(64), ForeignKey("trips.trip_id"), nullable=True)
        timestamp = Column(DateTime, default=datetime.utcnow, index=True, nullable=False)
        latitude = Column(Float, nullable=False)
        longitude = Column(Float, nullable=False)
        speed_kmh = Column(Float, default=0.0)
        altitude_m = Column(Float, default=0.0)
        heading_deg = Column(Float, default=0.0)
        hdop_accuracy_m = Column(Float, default=0.0)
        satellites = Column(Integer, default=0)
        fix_quality = Column(String(32), default="3D Fix")

        def to_dict(self) -> Dict[str, Any]:
            return {
                "id": self.id,
                "trip_id": self.trip_id,
                "timestamp": self.timestamp.isoformat() if self.timestamp else None,
                "latitude": self.latitude,
                "longitude": self.longitude,
                "speed_kmh": self.speed_kmh,
                "altitude_m": self.altitude_m,
                "heading_deg": self.heading_deg,
                "hdop_accuracy_m": self.hdop_accuracy_m,
                "satellites": self.satellites,
                "fix_quality": self.fix_quality
            }

    class VideoClip(Base):
        __tablename__ = "videos"

        id = Column(Integer, primary_key=True, autoincrement=True)
        video_id = Column(String(64), unique=True, index=True, nullable=False)
        accident_id = Column(String(64), ForeignKey("accidents.accident_id"), nullable=True)
        camera_channel = Column(Integer, default=1)  # 1..4
        file_path = Column(String(256), nullable=False)
        duration_sec = Column(Float, default=600.0)
        file_size_bytes = Column(Integer, default=0)
        resolution = Column(String(32), default="1280x720")
        fps = Column(Integer, default=15)
        created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

        def to_dict(self) -> Dict[str, Any]:
            return {
                "id": self.id,
                "video_id": self.video_id,
                "accident_id": self.accident_id,
                "camera_channel": self.camera_channel,
                "file_path": self.file_path,
                "duration_sec": self.duration_sec,
                "file_size_bytes": self.file_size_bytes,
                "resolution": self.resolution,
                "fps": self.fps,
                "created_at": self.created_at.isoformat() if self.created_at else None
            }

    class ReportRecord(Base):
        __tablename__ = "reports"

        id = Column(Integer, primary_key=True, autoincrement=True)
        report_id = Column(String(64), unique=True, index=True, nullable=False)
        accident_id = Column(String(64), ForeignKey("accidents.accident_id"), nullable=False)
        file_format = Column(String(16), default="HTML")  # HTML, JSON, PDF
        file_path = Column(String(256), nullable=False)
        generated_at = Column(DateTime, default=datetime.utcnow, nullable=False)

        def to_dict(self) -> Dict[str, Any]:
            return {
                "id": self.id,
                "report_id": self.report_id,
                "accident_id": self.accident_id,
                "file_format": self.file_format,
                "file_path": self.file_path,
                "generated_at": self.generated_at.isoformat() if self.generated_at else None
            }

    # Backward compatibility aliases
    BlackBoxEvent = AccidentRecord
    TelemetryLog = SensorDataLog
    SystemLog = Vehicle
else:
    class DummyModel:
        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)
        def to_dict(self) -> Dict[str, Any]:
            return self.__dict__

    Vehicle = Driver = Trip = SensorDataLog = AccidentRecord = GPSLog = VideoClip = ReportRecord = DummyModel
    BlackBoxEvent = AccidentRecord
    TelemetryLog = SensorDataLog
    SystemLog = Vehicle
