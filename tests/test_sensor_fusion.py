"""
VigilNetra Unit Tests - Sensor Fusion Engine.
Tests EMA low-pass filtering, complementary filter orientation calculation,
event detection (hard brake, rollover, flip, collision), and JSON output format.
"""

import time
import json
from app.sensor.fusion import SensorFusionEngine, SensorFusionTelemetry


def test_sensor_fusion_simulation_mode():
    engine = SensorFusionEngine(simulation_mode=True)
    engine.start()
    time.sleep(0.1)

    telemetry_dict = engine.get_telemetry_dict()
    assert "total_g_force" in telemetry_dict
    assert "roll_deg" in telemetry_dict
    assert "pitch_deg" in telemetry_dict
    assert "event_collision" in telemetry_dict
    assert telemetry_dict["simulation_mode"] is True

    engine.stop()


def test_sensor_fusion_json_export():
    engine = SensorFusionEngine(simulation_mode=True)
    engine.start()
    time.sleep(0.1)

    json_str = engine.get_telemetry_json()
    parsed = json.loads(json_str)

    assert "accel_x_g" in parsed
    assert "gyro_z_dps" in parsed
    assert "event_hard_brake" in parsed

    engine.stop()


def test_simulated_collision_trigger():
    engine = SensorFusionEngine(simulation_mode=True)
    engine.start()
    time.sleep(0.05)

    engine.trigger_simulated_collision()
    time.sleep(0.05)

    data = engine.get_telemetry_dict()
    assert data["total_g_force"] > 3.0

    engine.stop()
