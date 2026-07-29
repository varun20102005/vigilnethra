# 📘 VigilNetra - Complete Master System Documentation & Architecture Guide

Welcome to the comprehensive master documentation for **VigilNetra AI Automotive Black Box & Telematics System**.

---

## 🏗️ 1. Architecture Document

VigilNetra is structured into 5 clean, decoupled architectural layers:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            FASTAPI WEB DASHBOARD                            │
│  - Live Telematics  - 4-Cam Video Stream  - Leaflet GPS Map  - PDF Reports  │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │
┌──────────────────────────────────────▼──────────────────────────────────────┐
│                    VIGILNETRA WORKFLOW ORCHESTRATOR                         │
│  - Boot Sequence   - Crash Detection Trigger   - Emergency Dispatch Routine │
└───────┬──────────────────────────────┬──────────────────────────────┬───────┘
        │                              │                              │
┌───────▼──────────────┐    ┌──────────▼───────────┐    ┌─────────────▼─────────┐
│ AI & ML PERCEPTION   │    │ TELEMATICS & SENSORS │    │ COMMUNICATION & CLOUD │
│ - AI Vision Hazards  │    │ - MPU6050 Sensor     │    │ - SIM800L GSM Emergency│
│ - Open3D Stereo      │    │ - u-blox NEO-M8N GPS │    │ - Dual Cloud Sync     │
│ - ML Severity 5-Class│    │ - OBD-II Reader      │    │ - SQLite DB Engine    │
└──────────────────────┘    └──────────────────────┘    └───────────────────────┘
```

---

## 🔀 2. End-to-End Incident Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    participant Sensor as IMU/GPIO/OBD Sensors
    participant Camera as Multi-Camera Buffer
    participant AI as AI Vision & Open3D
    participant Orchestrator as Workflow Orchestrator
    participant GSM as SIM800L Modem
    participant DB as SQLite DB
    participant Cloud as Cloud Sync Manager

    Sensor->>Orchestrator: Collision Threshold Trigger (||a|| >= 3.5G)
    Orchestrator->>Camera: Lock & Extract Pre/Post 5m Video Clip
    Orchestrator->>AI: Analyze Hazards (Fire, Smoke, Windshield Cracks, Stereo 3D Depth)
    AI-->>Orchestrator: Return Hazard Payload & 5-Class Severity
    Orchestrator->>GSM: Dispatch Emergency SOS SMS + Voice Call
    Orchestrator->>DB: Persist Incident Record to SQLite
    Orchestrator->>Cloud: Enqueue Video, Report, & Telemetry for Cloud Sync
```

---

## 🛠️ 3. Hardware Requirements & Pinout Wiring

| Hardware Component | Raspberry Pi Zero 2W Pin | Wire Connection | Function Description |
| :--- | :--- | :--- | :--- |
| **MPU6050 IMU** | Pin 3 (GPIO 2 / SDA) | I2C SDA | Accelerometer & Gyroscope SDA |
| **MPU6050 IMU** | Pin 5 (GPIO 3 / SCL) | I2C SCL | Accelerometer & Gyroscope SCL |
| **u-blox NEO-M8N GPS** | Pin 8 (GPIO 14 / TXD) | UART RXD | GPS Serial Transmit |
| **u-blox NEO-M8N GPS** | Pin 10 (GPIO 15 / RXD) | UART TXD | GPS Serial Receive |
| **SIM800L GSM Modem** | USB-to-UART Adapter (`/dev/ttyUSB0`) | USB Port | Cellular Emergency SMS & Voice Call |
| **Impact Sensor Switch** | Pin 15 (GPIO 22) | Digital IN | Physical Collision Switch |
| **Tilt Sensor Switch** | Pin 16 (GPIO 23) | Digital IN | Physical Rollover Switch |
| **Buzzer Alarm** | Pin 18 (GPIO 24) | Digital OUT | Emergency Audio Alarm |
| **4x Cameras** | USB Hub / CSI Adapter | USB / CSI | 4 Camera Channels (Front, Cabin, Rear, Side) |

---

## ⚡ 4. Software Setup & Installation

Clone the repository and run the 1-step installer script:

```bash
cd /home/pi
git clone https://github.com/vigilnetra/vigilnetra.git
cd vigilnetra
chmod +x deploy/install_rpi_zero2w.sh
./deploy/install_rpi_zero2w.sh
```

---

## 📡 5. REST API Documentation

| Endpoint | Method | Response Model | Description |
| :--- | :--- | :--- | :--- |
| `/api/status` | `GET` | `SystemHealth` | Returns CPU, RAM, temperature, & edge thread metrics |
| `/api/telemetry/live` | `GET` | `TelemetryPacket` | Consolidated real-time GPS, OBD-II, & IMU packet |
| `/api/video/feed` | `GET` | `StreamingResponse` | Live MJPEG camera feed (Channel 1..4 or Quad-View) |
| `/api/ml/predict_severity` | `POST` | `Dict[str, Any]` | Predicts 5-class accident severity using ML model |
| `/api/ai/accident_detection` | `GET` | `AIAccidentDetectionPayload` | Vision hazard analysis (Fire, Smoke, Cracks, Rollover) |
| `/api/incidents` | `GET` | `List[Dict[str, Any]]` | SQLite black box crash incident history |
| `/api/incidents/trigger` | `POST` | `Dict[str, Any]` | Triggers 13-stage emergency workflow snapshot |
| `/api/sos/emergency` | `POST` | `Dict[str, Any]` | Dispatches SIM800L emergency SMS & voice call |
| `/api/reports/{event_id}` | `GET` | `FileResponse` | Serves HTML Black Box investigation report |
| `/api/reports/{event_id}/pdf` | `GET` | `FileResponse` | Serves ReportLab PDF incident report |

---

## 🧪 6. Testing Guide

Run the full automated Pytest suite (44 passing tests across 16 modules):

```bash
pytest tests/ -v
```

---

## 🔍 7. Troubleshooting Guide

| Issue | Root Cause | Resolution Command |
| :--- | :--- | :--- |
| **Service Not Running** | Systemd unit issue or crash | `sudo systemctl status vigilnetra.service` |
| **GPS Fix Unavailable** | Serial port or sky obstruction | Check `/dev/ttyAMA0` and satellite count via `/api/gps/live` |
| **GSM SMS Failure** | SIM card PIN or signal loss | Query `AT+CPIN?` and `AT+CSQ` via `SIM800LDriver` |
| **High Memory Usage** | Video buffer overflow | Ensure `FRAME_WIDTH=640` and `FRAME_HEIGHT=360` in `settings.py` |

---

## 🧹 8. Maintenance Guide

- **Log Rotation**: Automated via `/etc/logrotate.d/vigilnetra` (10 MB limit per file, 5 rotated backups).
- **Database Maintenance**: Perform SQLite WAL checkpointing / vacuuming using `PRAGMA wal_checkpoint(FULL);`.
- **System Watchdog**: Managed via `vigilnetra-watchdog.service` polling `/api/status` every 15 seconds.
