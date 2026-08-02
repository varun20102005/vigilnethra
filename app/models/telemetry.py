"""
VigilNetra Data Models & Pydantic Schemas.
Represents telemetry packets, sensor readings, incident events, and health metrics.
"""

from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class GPSData(BaseModel):
    latitude: float = Field(default=37.7749, description="Current Latitude")
    longitude: float = Field(default=-122.4194, description="Current Longitude")
    altitude: float = Field(default=15.0, description="Altitude in meters")
    speed_kmh: float = Field(default=0.0, description="Speed in kilometers per hour")
    heading: float = Field(default=0.0, description="Vehicle heading in degrees (0-360)")
    satellites: int = Field(default=8, description="Connected GPS satellites")
    fix_status: str = Field(default="3D Fix", description="GPS fix quality status")


class SensorData(BaseModel):
    speed_obd_kmh: float = Field(default=0.0, description="OBD-II vehicle speed")
    rpm: int = Field(default=0, description="Engine RPM")
    coolant_temp_c: float = Field(default=90.0, description="Engine coolant temp in Celsius")
    fuel_level_percent: float = Field(default=85.0, description="Fuel level percentage")
    g_force_x: float = Field(default=0.0, description="Longitudinal acceleration in Gs")
    g_force_y: float = Field(default=0.0, description="Lateral acceleration in Gs")
    g_force_z: float = Field(default=1.0, description="Vertical acceleration in Gs")
    total_g_force: float = Field(default=1.0, description="Combined G-force magnitude")
    ultrasonic_front_cm: float = Field(default=150.0, description="Front distance reading")
    ultrasonic_rear_cm: float = Field(default=200.0, description="Rear distance reading")
    roll_deg: float = Field(default=0.0, description="Vehicle roll angle from IMU complementary filter")
    pitch_deg: float = Field(default=0.0, description="Vehicle pitch angle from IMU complementary filter")


class AIDetectionResult(BaseModel):
    forward_collision_warning: bool = Field(default=False, description="FCW alert status")
    driver_drowsy: bool = Field(default=False, description="Drowsiness detection status")
    driver_distracted: bool = Field(default=False, description="Distraction alert status")
    detected_objects_count: int = Field(default=0, description="Number of detected vehicles/pedestrians")
    closest_object_distance_m: float = Field(default=25.0, description="Estimated distance to lead vehicle")


class TelemetryPacket(BaseModel):
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    device_id: str = Field(default="vigilnetra-box-01")
    gps: GPSData = Field(default_factory=GPSData)
    sensors: SensorData = Field(default_factory=SensorData)
    ai: AIDetectionResult = Field(default_factory=AIDetectionResult)


class IncidentEvent(BaseModel):
    event_id: str
    timestamp: str
    event_type: str = Field(..., description="CRASH_IMPACT, HARSH_BRAKING, SOS_BUTTON, DROWSINESS_ALERT")
    severity: str = Field(default="HIGH", description="LOW, MEDIUM, HIGH, CRITICAL")
    latitude: float
    longitude: float
    speed_kmh: float
    max_g_force: float
    video_clip_path: Optional[str] = None
    telemetry_snapshot: Dict[str, Any] = Field(default_factory=dict)
    cloud_synced: bool = False


class SystemHealth(BaseModel):
    cpu_usage_percent: float
    memory_usage_percent: float
    disk_usage_percent: float
    cpu_temp_c: float
    uptime_seconds: float
    active_threads: int
    camera_active: bool
    gps_active: bool
    gsm_active: bool
