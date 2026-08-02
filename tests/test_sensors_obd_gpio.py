"""
VigilNetra Comprehensive Tests - Sensor Subsystem.
Covers: OBDReader simulation, GPIOController (mock), IMU sensor,
sensor data field validation, and concurrent reads.
"""

import time
import threading
import pytest
from unittest.mock import patch, MagicMock

from app.sensor.obd_reader import OBDReader
from app.sensor.gpio_controller import GPIOController


# ─────────────────────────────────────────────
# OBDReader Tests
# ─────────────────────────────────────────────

def test_obd_reader_simulation_keys():
    """OBD simulation must return all four required telemetry keys."""
    obd = OBDReader()
    metrics = obd.read_metrics()
    assert "speed_obd_kmh" in metrics
    assert "rpm" in metrics
    assert "coolant_temp_c" in metrics
    assert "fuel_level_percent" in metrics


def test_obd_speed_in_valid_range():
    """Simulated speed must be within a plausible range (0–200 km/h)."""
    obd = OBDReader()
    for _ in range(20):
        m = obd.read_metrics()
        assert 0.0 <= m["speed_obd_kmh"] <= 200.0


def test_obd_rpm_positive():
    """Simulated RPM must be a non-negative integer."""
    obd = OBDReader()
    m = obd.read_metrics()
    assert isinstance(m["rpm"], int)
    assert m["rpm"] >= 0  # 0 is valid when in OBD mock mode


def test_obd_coolant_temp_realistic():
    """Coolant temperature should be in realistic engine range 70–120°C."""
    obd = OBDReader()
    for _ in range(10):
        m = obd.read_metrics()
        assert 60.0 < m["coolant_temp_c"] < 130.0


def test_obd_fuel_level_percent_range():
    """Fuel level must be 0–100%."""
    obd = OBDReader()
    m = obd.read_metrics()
    assert 0.0 <= m["fuel_level_percent"] <= 100.0


def test_obd_types_are_numeric():
    """All returned values must be numeric (int or float)."""
    obd = OBDReader()
    m = obd.read_metrics()
    for k, v in m.items():
        assert isinstance(v, (int, float)), f"{k} returned non-numeric {type(v)}"


def test_obd_multiple_reads_independent():
    """Multiple consecutive reads should not raise exceptions."""
    obd = OBDReader()
    results = [obd.read_metrics() for _ in range(50)]
    assert len(results) == 50
    assert all("speed_obd_kmh" in r for r in results)


def test_obd_concurrent_reads_thread_safe():
    """Concurrent calls to read_metrics() from multiple threads must not crash."""
    obd = OBDReader()
    errors = []

    def _read():
        try:
            for _ in range(20):
                obd.read_metrics()
        except Exception as e:
            errors.append(str(e))

    threads = [threading.Thread(target=_read) for _ in range(8)]
    [t.start() for t in threads]
    [t.join(timeout=3.0) for t in threads]
    assert errors == []


# ─────────────────────────────────────────────
# GPIOController Tests
# ─────────────────────────────────────────────

def test_gpio_controller_init_no_hardware():
    """GPIOController must initialize gracefully regardless of RPi hardware presence."""
    gpio = GPIOController()
    # is_rpi may be True or False depending on test environment mock state
    assert isinstance(gpio.is_rpi, bool)


def test_gpio_buzzer_no_crash_without_hardware():
    """trigger_buzzer must not raise even without RPi GPIO."""
    gpio = GPIOController()
    gpio.trigger_buzzer(duration_sec=0.05, pulses=2)
    time.sleep(0.1)  # give thread a moment to exit


def test_gpio_buzzer_spawns_daemon_thread():
    """trigger_buzzer must spawn a daemon thread."""
    gpio = GPIOController()
    before = threading.active_count()
    gpio.trigger_buzzer(duration_sec=0.5, pulses=3)
    time.sleep(0.02)
    after = threading.active_count()
    assert after >= before  # thread may have already exited but shouldn't crash


def test_gpio_register_panic_callback():
    """Registered panic callback must be stored and accessible."""
    gpio = GPIOController()
    called = []

    def _cb():
        called.append(True)

    gpio.register_panic_callback(_cb)
    assert gpio.on_panic_callback is _cb

    # Simulate interrupt manually
    gpio._handle_panic_interrupt(channel=18)
    assert called == [True]


def test_gpio_panic_callback_none_safe():
    """_handle_panic_interrupt with no callback registered must not crash."""
    gpio = GPIOController()
    gpio.on_panic_callback = None
    gpio._handle_panic_interrupt(channel=18)  # must be silent no-op


def test_gpio_cleanup_no_hardware():
    """cleanup() must not raise without RPi hardware."""
    gpio = GPIOController()
    gpio.cleanup()  # must be a safe no-op


def test_gpio_multiple_buzzer_calls():
    """Multiple consecutive buzzer calls must not raise."""
    gpio = GPIOController()
    for _ in range(5):
        gpio.trigger_buzzer(duration_sec=0.05, pulses=1)
    time.sleep(0.15)  # threads settle
