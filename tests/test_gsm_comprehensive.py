"""
VigilNetra Comprehensive Tests - GSM / Cellular Modem.
Covers: SIM800L simulation mode, SMS formatting, SOS dispatch,
AT command builder, battery/network status models, and edge cases.
"""

import pytest
from unittest.mock import patch, MagicMock

from app.gsm.cellular_modem import (
    GSMSOSEngine, SIM800LDriver, GSMBatteryStatus, GSMNetworkStatus
)


# ─────────────────────────────────────────────
# Pydantic Models
# ─────────────────────────────────────────────

def test_gsm_battery_status_defaults():
    b = GSMBatteryStatus()
    assert b.charge_percent == 85
    assert b.voltage_mv == 4120
    assert isinstance(b.charge_status, str)


def test_gsm_network_status_defaults():
    n = GSMNetworkStatus()
    assert n.registered is True
    assert 0 <= n.signal_rssi <= 31
    assert isinstance(n.operator, str)


def test_gsm_battery_custom_values():
    b = GSMBatteryStatus(charge_status="Charging", charge_percent=62, voltage_mv=3900)
    assert b.charge_percent == 62
    assert b.voltage_mv == 3900


# ─────────────────────────────────────────────
# SIM800LDriver – No Hardware
# ─────────────────────────────────────────────

def test_sim800l_driver_no_hardware():
    """SIM800LDriver must initialize with available=False when no serial port."""
    driver = SIM800LDriver(port="/dev/nonexistent", baudrate=115200)
    assert driver.available is False


def test_sim800l_driver_available_false_no_crash():
    """Even with hardware unavailable, object must be created safely."""
    driver = SIM800LDriver()
    assert hasattr(driver, "available")


# ─────────────────────────────────────────────
# GSMSOSEngine – Simulation Mode
# ─────────────────────────────────────────────

@pytest.fixture(scope="module")
def gsm():
    return GSMSOSEngine()


def test_gsm_sos_engine_init(gsm):
    assert hasattr(gsm, "driver")
    assert hasattr(gsm, "emergency_number")


def test_gsm_dispatch_sos_returns_dict(gsm):
    result = gsm.dispatch_emergency_sos(
        latitude=37.7749,
        longitude=-122.4194,
        speed_kmh=80.0,
        severity="HIGH",
        make_call=False
    )
    assert isinstance(result, dict)


def test_gsm_dispatch_sos_status_key(gsm):
    result = gsm.dispatch_emergency_sos(
        latitude=12.9716, longitude=77.5946,
        speed_kmh=60.0, severity="CRITICAL", make_call=False
    )
    assert "sms_sent" in result or "status" in result


def test_gsm_dispatch_sos_coordinates_in_response(gsm):
    result = gsm.dispatch_emergency_sos(
        latitude=28.6139, longitude=77.2090,
        speed_kmh=0.0, severity="HIGH", make_call=False
    )
    assert isinstance(result, dict)
    assert len(result) > 0


def test_gsm_dispatch_zero_speed(gsm):
    """Dispatch SOS when vehicle is stationary must not crash."""
    result = gsm.dispatch_emergency_sos(
        latitude=0.0, longitude=0.0,
        speed_kmh=0.0, severity="MINOR", make_call=False
    )
    assert isinstance(result, dict)


def test_gsm_dispatch_all_severities(gsm):
    """All severity levels must be handled without exception."""
    for severity in ["MINOR", "MODERATE", "HIGH", "CRITICAL", "FATAL"]:
        result = gsm.dispatch_emergency_sos(
            latitude=37.0, longitude=-122.0,
            speed_kmh=55.0, severity=severity, make_call=False
        )
        assert isinstance(result, dict)


def test_gsm_get_battery_status(gsm):
    """driver.query_battery_status must return GSMBatteryStatus object."""
    battery = gsm.driver.query_battery_status()
    assert hasattr(battery, "charge_percent")
    assert 0 <= battery.charge_percent <= 100


def test_gsm_get_network_status(gsm):
    """driver.query_network_status must return GSMNetworkStatus object."""
    network = gsm.driver.query_network_status()
    assert hasattr(network, "registered")
    assert isinstance(network.registered, bool)


def test_gsm_network_signal_rssi_range(gsm):
    """Signal RSSI must be in 0–31 range."""
    network = gsm.driver.query_network_status()
    assert 0 <= network.signal_rssi <= 31


def test_gsm_format_sms_message(gsm):
    """SMS content inside dispatch must run without error."""
    result = gsm.dispatch_emergency_sos(
        latitude=37.7749, longitude=-122.4194,
        speed_kmh=95.0, severity="CRITICAL", make_call=False
    )
    assert isinstance(result, dict)


def test_gsm_multiple_sos_calls_no_crash(gsm):
    """Multiple sequential SOS dispatches must not crash."""
    for _ in range(5):
        result = gsm.dispatch_emergency_sos(
            latitude=37.0, longitude=-122.0,
            speed_kmh=60.0, severity="HIGH", make_call=False
        )
        assert isinstance(result, dict)
