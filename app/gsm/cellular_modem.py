"""
VigilNetra SIM800L GSM/GPRS Emergency Telematics Module.
Interfaces via AT Commands with SIM800L / SIM7600 / EC25 hardware modems.
Functions:
- Emergency SMS dispatch with Google Maps link, Vehicle ID, Driver Name, Severity, GPS, & Battery status.
- Emergency voice call initiation (`ATD<number>;`).
- Network registration check (`AT+CREG?`) with exponential backoff retry mechanism.
- SIM800L Battery & Power monitor (`AT+CBC`).
- Built-in simulation mode for desktop testing without GSM hardware.
"""

import time
try:
    import serial
except ImportError:
    serial = None
import threading
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field
from app.config.settings import settings

logger = logging.getLogger("VigilNetra.GSM")


class GSMBatteryStatus(BaseModel):
    charge_status: str = Field(default="Powered", description="Not Charging, Charging, Full")
    charge_percent: int = Field(default=85, description="Battery level 0-100%")
    voltage_mv: int = Field(default=4120, description="Battery voltage in millivolts")


class GSMNetworkStatus(BaseModel):
    registered: bool = Field(default=True, description="True if registered to cellular network")
    signal_rssi: int = Field(default=24, description="Signal strength 0-31 (31=max)")
    operator: str = Field(default="4G LTE / SIM800L", description="Cellular operator name")


class SIM800LDriver:
    """AT Command Serial Driver for SIM800L GSM Module."""

    def __init__(self, port: str = None, baudrate: int = None, timeout: float = 3.0):
        self.port = port or settings.GSM_SERIAL_PORT
        self.baudrate = baudrate or settings.GSM_BAUDRATE
        self.timeout = timeout
        self.serial_conn = None
        self.available = False
        self.lock = threading.Lock()
        self._init_modem()

    def _init_modem(self):
        """Attempts connection to SIM800L serial port and verifies AT response."""
        try:
            self.serial_conn = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
            time.sleep(0.5)
            if self._send_at("AT", wait_response="OK", timeout=2.0):
                self.available = True
                # Disable command echo for clean output
                self._send_at("ATE0")
                logger.info(f"SIM800L GSM modem hardware initialized on {self.port} @ {self.baudrate} baud.")
            else:
                self.available = False
        except Exception:
            self.available = False
            logger.info(f"SIM800L GSM serial port ({self.port}) not found. Running in simulation mode.")

    def _send_at(self, command: str, wait_response: str = "OK", timeout: float = 3.0) -> bool:
        """Helper to transmit AT command and await expected response string."""
        if not self.serial_conn or not self.serial_conn.is_open:
            return False

        with self.lock:
            try:
                self.serial_conn.reset_input_buffer()
                self.serial_conn.write(f"{command}\r\n".encode('ascii'))
                start_time = time.time()
                response = ""

                while time.time() - start_time < timeout:
                    if self.serial_conn.in_waiting > 0:
                        chunk = self.serial_conn.read(self.serial_conn.in_waiting).decode('ascii', errors='ignore')
                        response += chunk
                        if wait_response in response:
                            return True
                    time.sleep(0.05)
                return False
            except Exception as e:
                logger.error(f"GSM AT command error ('{command}'): {e}")
                return False

    def query_network_status(self) -> GSMNetworkStatus:
        """Queries network registration status (AT+CREG?) and signal quality (AT+CSQ)."""
        if not self.available or not self.serial_conn:
            return GSMNetworkStatus(registered=True, signal_rssi=22, operator="Simulated Cellular Network")

        registered = False
        rssi = 0

        # Query CREG (Network Registration)
        try:
            with self.lock:
                self.serial_conn.write(b"AT+CREG?\r\n")
                time.sleep(0.3)
                resp = self.serial_conn.read_all().decode('ascii', errors='ignore')
                if "+CREG: 0,1" in resp or "+CREG: 0,5" in resp or "+CREG: 1" in resp or "+CREG: 5" in resp:
                    registered = True

            # Query CSQ (Signal Quality)
            with self.lock:
                self.serial_conn.write(b"AT+CSQ\r\n")
                time.sleep(0.3)
                resp_csq = self.serial_conn.read_all().decode('ascii', errors='ignore')
                if "+CSQ:" in resp_csq:
                    try:
                        parts = resp_csq.split("+CSQ:")[1].split(",")[0].strip()
                        rssi = int(parts)
                    except Exception:
                        rssi = 15
        except Exception as e:
            logger.debug(f"GSM network status query exception: {e}")

        return GSMNetworkStatus(registered=registered, signal_rssi=rssi, operator="SIM800L GSM Network")

    def query_battery_status(self) -> GSMBatteryStatus:
        """Queries SIM800L internal battery voltage & charge level (AT+CBC)."""
        if not self.available or not self.serial_conn:
            return GSMBatteryStatus(charge_status="Charging", charge_percent=88, voltage_mv=4150)

        try:
            with self.lock:
                self.serial_conn.write(b"AT+CBC\r\n")
                time.sleep(0.3)
                resp = self.serial_conn.read_all().decode('ascii', errors='ignore')
                if "+CBC:" in resp:
                    # Format: +CBC: <bcs>,<bcl>,<volts>
                    parts = resp.split("+CBC:")[1].split("\r")[0].strip().split(",")
                    bcs = int(parts[0])  # 0=no charge, 1=charging, 2=full
                    bcl = int(parts[1])  # 0-100%
                    volts = int(parts[2])  # mV
                    bcs_map = {0: "Not Charging", 1: "Charging", 2: "Full"}
                    return GSMBatteryStatus(
                        charge_status=bcs_map.get(bcs, "Powered"),
                        charge_percent=bcl,
                        voltage_mv=volts
                    )
        except Exception as e:
            logger.debug(f"GSM battery query exception: {e}")

        return GSMBatteryStatus(charge_status="Powered", charge_percent=85, voltage_mv=4100)

    def send_sms(self, recipient_number: str, message_text: str) -> bool:
        """Sends an SMS text message using SIM800L PDU/Text mode (AT+CMGF=1)."""
        if not self.available or not self.serial_conn:
            logger.info(f"[SIMULATION] SMS sent to {recipient_number}:\n{message_text}")
            return True

        try:
            with self.lock:
                # Set Text Mode
                self.serial_conn.write(b"AT+CMGF=1\r\n")
                time.sleep(0.3)

                # Set recipient phone number
                cmd = f'AT+CMGS="{recipient_number}"\r\n'
                self.serial_conn.write(cmd.encode('ascii'))
                time.sleep(0.5)

                # Send body text + CTRL+Z (0x1A)
                self.serial_conn.write(f"{message_text}\x1A".encode('utf-8'))
                time.sleep(3.0)
                resp = self.serial_conn.read_all().decode('ascii', errors='ignore')

                if "+CMGS:" in resp or "OK" in resp:
                    logger.info(f"SMS successfully delivered to {recipient_number}")
                    return True
                return False
        except Exception as e:
            logger.error(f"Error sending SMS via SIM800L: {e}")
            return False

    def make_voice_call(self, phone_number: str, call_duration_sec: int = 15) -> bool:
        """Initiates an emergency voice call (`ATD<number>;`)."""
        if not self.available or not self.serial_conn:
            logger.info(f"[SIMULATION] Emergency voice call initiated to {phone_number} ({call_duration_sec}s)")
            return True

        try:
            with self.lock:
                # Dial number
                dial_cmd = f"ATD{phone_number};\r\n"
                self.serial_conn.write(dial_cmd.encode('ascii'))
                logger.info(f"Dialing emergency number {phone_number}...")

            # Keep call active for duration
            time.sleep(call_duration_sec)

            # Hang up call
            with self.lock:
                self.serial_conn.write(b"ATH\r\n")
                logger.info("Emergency voice call hung up (ATH).")
            return True
        except Exception as e:
            logger.error(f"Error making voice call: {e}")
            return False


class GSMSOSEngine:
    """
    Main GSM Emergency SOS Manager.
    Handles network registration retries with exponential backoff, formatted emergency SMS,
    voice calling, and telemetry reporting.
    """

    def __init__(self,
                 emergency_number: str = None,
                 vehicle_id: str = "VIGILNETRA-BOX-01",
                 driver_name: str = "John Doe (Primary Driver)",
                 max_network_retries: int = 4):
        self.emergency_number = emergency_number or settings.EMERGENCY_CONTACT_NUMBER
        self.vehicle_id = vehicle_id
        self.driver_name = driver_name
        self.max_retries = max_network_retries

        self.driver = SIM800LDriver()

    def dispatch_emergency_sos(self,
                               latitude: float,
                               longitude: float,
                               speed_kmh: float = 0.0,
                               severity: str = "HIGH",
                               make_call: bool = True) -> Dict[str, Any]:
        """
        Dispatches emergency SOS.
        1. Checks cellular network registration (retries with backoff if unattached).
        2. Queries battery voltage status.
        3. Constructs structured emergency message payload.
        4. Sends SMS to emergency recipient.
        5. Optionally initiates voice call.
        """
        logger.warning(f"DISPATCHING EMERGENCY SOS! Severity: {severity} | Position: {latitude:.6f}, {longitude:.6f}")

        # Step 1: Network Registration Check with Retry Backoff
        network_ready = self._wait_for_network_registration()

        # Step 2: Query SIM800L Battery Status
        battery_info = self.driver.query_battery_status()

        # Step 3: Format Structured Emergency Message
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        maps_link = f"https://maps.google.com/?q={latitude:.6f},{longitude:.6f}"

        sms_body = (
            f"🚨 VIGILNETRA ACCIDENT SOS 🚨\n"
            f"Vehicle ID: {self.vehicle_id}\n"
            f"Driver: {self.driver_name}\n"
            f"Severity: {severity}\n"
            f"Time: {timestamp}\n"
            f"GPS: {latitude:.6f}, {longitude:.6f} (Spd: {speed_kmh:.1f} km/h)\n"
            f"Batt: {battery_info.charge_percent}% ({battery_info.voltage_mv}mV)\n"
            f"Map: {maps_link}"
        )

        # Step 4: Transmit Emergency SMS
        sms_sent = self.driver.send_sms(self.emergency_number, sms_body)

        # Step 5: Optional Emergency Voice Call
        call_success = False
        if make_call and (sms_sent or network_ready):
            call_success = self.driver.make_voice_call(self.emergency_number, call_duration_sec=10)

        return {
            "status": "SUCCESS" if (sms_sent or call_success) else "FAILED",
            "sms_sent": sms_sent,
            "call_initiated": call_success,
            "network_registered": network_ready,
            "vehicle_id": self.vehicle_id,
            "driver_name": self.driver_name,
            "severity": severity,
            "timestamp": timestamp,
            "latitude": latitude,
            "longitude": longitude,
            "battery": battery_info.model_dump() if hasattr(battery_info, "model_dump") else battery_info.dict(),
            "maps_url": maps_link
        }

    def _wait_for_network_registration(self) -> bool:
        """Polls network status with exponential backoff if hardware is unattached."""
        retry_delay = 1.0
        for attempt in range(1, self.max_retries + 1):
            net_status = self.driver.query_network_status()
            if net_status.registered:
                return True
            logger.warning(f"Cellular network unattached. Retry attempt {attempt}/{self.max_retries} in {retry_delay:.1f}s...")
            time.sleep(retry_delay)
            retry_delay *= 2.0
        return False
