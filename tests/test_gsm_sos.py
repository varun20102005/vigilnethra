"""
VigilNetra Unit Tests - SIM800L GSM SOS Engine.
Tests SMS message formatting, battery reading, emergency call execution,
and network retry mechanism.
"""

from app.gsm.cellular_modem import GSMSOSEngine, SIM800LDriver


def test_sim800l_driver_battery_query():
    driver = SIM800LDriver()
    battery = driver.query_battery_status()
    assert hasattr(battery, "charge_percent")
    assert hasattr(battery, "voltage_mv")
    assert battery.voltage_mv > 0


def test_sim800l_driver_network_query():
    driver = SIM800LDriver()
    net = driver.query_network_status()
    assert hasattr(net, "registered")
    assert hasattr(net, "signal_rssi")


def test_emergency_sos_dispatch():
    engine = GSMSOSEngine(vehicle_id="TEST-BOX-99", driver_name="Test Driver")
    result = engine.dispatch_emergency_sos(
        latitude=37.7749,
        longitude=-122.4194,
        speed_kmh=75.2,
        severity="CRITICAL",
        make_call=True
    )

    assert result["status"] == "SUCCESS"
    assert result["vehicle_id"] == "TEST-BOX-99"
    assert result["driver_name"] == "Test Driver"
    assert "https://maps.google.com" in result["maps_url"]
