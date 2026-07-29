"""
VigilNetra Unit Tests - Sensors & GPS.
"""

from app.sensor.imu_sensor import IMUSensor
from app.sensor.obd_reader import OBDReader
from app.gps.gps_tracker import GPSTracker


def test_imu_sensor_reading():
    imu = IMUSensor()
    gx, gy, gz, total_g = imu.read_accel_g()
    assert isinstance(total_g, float)
    assert total_g > 0.0


def test_obd_reader():
    obd = OBDReader()
    metrics = obd.read_metrics()
    assert "speed_obd_kmh" in metrics
    assert "rpm" in metrics


def test_gps_tracker():
    tracker = GPSTracker()
    loc = tracker.get_location()
    assert hasattr(loc, "latitude")
    assert hasattr(loc, "longitude")
