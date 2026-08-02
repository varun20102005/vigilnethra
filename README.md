# 🛡️ VigilNetra: AI-Powered Automotive Black Box & Telematics

[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104%2B-009688?logo=fastapi)](https://fastapi.tiangolo.com)
[![OpenCV](https://img.shields.io/badge/OpenCV-Computer_Vision-5C3EE8?logo=opencv)](https://opencv.org)
[![Open3D](https://img.shields.io/badge/Open3D-3D_Point_Cloud-3B82F6)](http://www.open3d.org)
[![ROS2](https://img.shields.io/badge/ROS2-Humble_Ready-22314E?logo=ros)](https://docs.ros.org/en/humble/)
[![Raspberry Pi](https://img.shields.io/badge/Raspberry_Pi-Compatible-C51A4A?logo=raspberrypi)](https://raspberrypi.org)

**VigilNetra** is a production-grade, edge-AI-powered Automotive Black Box and Telematics System designed for embedded vehicles (Raspberry Pi, Jetson Nano, industrial PCs). It combines continuous dual-camera dashcam recording with G-force collision detection, OBD-II vehicle diagnostic telemetry, 4G GSM emergency SMS SOS dispatch, Firebase cloud synchronization, MQTT telematics streaming, Open3D point cloud perception, and an interactive Bootstrap 5 web telemetry dashboard.

---

## 🌟 Key Features

1. **Continuous Video Ring Buffer (Flight Recorder)**
   - In-memory rolling ring buffer preserving 15 seconds of pre-collision video footage.
   - Automatically writes pre- and post-impact video clips (`.avi`) to storage upon crash impact or manual trigger.

2. **Multi-Sensor Fusion Engine**
   - **IMU G-Force Sensing**: MPU6050 6-DOF accelerometer reader detecting sudden decelerations, rollovers, and high G-force impacts.
   - **OBD-II / CAN Bus Reader**: Real-time extraction of vehicle velocity, engine RPM, coolant temperature, and fuel levels.
   - **NMEA GPS Tracking**: Live speed calculation, coordinates logging, bearing calculation, and geofence monitoring.

3. **Edge AI Perception & DMS**
   - **Forward Collision Warning (FCW)**: OpenCV/TensorFlow vision detection calculating distance to lead vehicles and obstacles.
   - **Driver Monitoring System (DMS)**: Detects driver fatigue, drowsiness (Eye Aspect Ratio - EAR), and distraction.
   - **Open3D LiDAR Perception**: Ground plane RANSAC removal, 3D point cloud segmentation, and obstacle clustering.

4. **Emergency Telematics & GSM Cellular Modem**
   - Direct serial AT command interface with SIM7600 / EC25 4G modems.
   - Dispatches emergency SOS SMS containing precise Google Maps GPS location links to emergency contacts upon impact or physical panic button push.

5. **Cloud Sync & Telemetry Pipeline**
   - **Offline-First Firebase Cloud Sync**: Syncs black box incident data and video clips to Firestore & Storage when network is available.
   - **MQTT Telemetry Publisher**: Real-time vehicle telematics publisher to local or fleet MQTT brokers.

6. **Interactive Bootstrap 5 Dashboard & Web Server**
   - Real-time speedometer, tachometer, G-force impact gauges, live video HUD stream (MJPEG), Chart.js flight recorder line graphs, incident log table, and manual SOS trigger.

7. **ROS2 Humble Ready**
   - Includes ROS2 Python node (`vigilnetra_ros`) publishing `/vigilnetra/gps/fix`, `/vigilnetra/imu/data`, and `/vigilnetra/vehicle/velocity` topics.

---

## 📁 Repository Folder Structure

```
c:/project/
├── app/
│   ├── api/              # FastAPI router endpoints & streaming video feed
│   ├── ai/               # TensorFlow/OpenCV FCW, DMS Drowsiness, Open3D point cloud
│   ├── camera/           # Multi-threaded OpenCV capture & video ring buffer
│   ├── cloud/            # Firebase Firestore/Storage sync & MQTT telemetry client
│   ├── config/           # Pydantic Settings & environment manager
│   ├── dashboard/        # Bootstrap 5 frontend (HTML5 templates, CSS, JS)
│   ├── database/         # SQLite database manager & SQLAlchemy ORM
│   ├── gps/              # NMEA serial GPS tracker & geofencing math
│   ├── gsm/              # Cellular modem SIM7600 driver & emergency SMS SOS
│   ├── models/           # Domain Pydantic models & SQLAlchemy ORM tables
│   ├── reports/          # Black box incident HTML/JSON report generator
│   ├── sensor/           # IMU MPU6050, OBD-II reader, and Raspberry Pi GPIO
│   └── utils/            # System health monitor, logger, and geo math
├── ros2_ws/              # ROS2 workspace package (package.xml, setup.py, telemetry_node)
├── models/               # Pre-trained AI model weights directory (.tflite / .onnx)
├── tests/                # Pytest unit and integration test suite
├── logs/                 # System log output storage
├── reports/              # Generated incident reports & video clips storage
├── Dockerfile            # Container deployment definition
├── docker-compose.yml    # Docker Compose (App + Eclipse Mosquitto MQTT Broker)
├── requirements.txt      # Python dependencies
├── .env.example          # Environment variables template
├── main.py               # Main application entry point
└── README.md             # Project documentation
```

---

## 🚀 Quick Start Guide

### Prerequisites
- Python 3.10+
- `pip` package manager
- OpenCV system libraries (`libgl1-mesa-glx` on Linux/Raspberry Pi)

### 1. Clone & Setup Environment
```bash
# Clone the repository
git clone https://github.com/your-org/vigilnetra.git
cd vigilnetra

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy the `.env.example` file to `.env` and update port numbers, camera index, or threshold settings:
```bash
cp .env.example .env
```

### 3. Launch VigilNetra Server
```bash
python main.py
```
Open your browser and navigate to: **`http://localhost:8000`** to view the live dashboard!

---

## 🐳 Docker Deployment

Run VigilNetra with Docker Compose (includes local Mosquitto MQTT broker):

```bash
docker-compose up --build -d
```
The dashboard will be live at `http://localhost:8000`.

---

## 🤖 ROS2 Integration Setup

Build and run the ROS2 telemetry node:

```bash
cd ros2_ws
colcon build
source install/setup.bash
ros2 run vigilnetra_ros telemetry_node
```

Verify active ROS2 topics:
```bash
ros2 topic list
# Output:
# /vigilnetra/gps/fix
# /vigilnetra/imu/data
# /vigilnetra/vehicle/velocity
```

---

## 🧪 Running Tests

Execute the unit and integration test suite using Pytest:

```bash
pytest tests/ -v
```

---

## 📡 API Reference Endpoint Overview

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Web Telemetry Dashboard UI |
| `GET` | `/api/status` | Edge hardware CPU, RAM, disk & temp health |
| `GET` | `/api/telemetry/live` | Real-time vehicle sensor & GPS JSON packet |
| `GET` | `/api/video/feed` | MJPEG live camera stream with HUD overlay |
| `GET` | `/api/incidents` | List of stored black box crash events |
| `POST` | `/api/incidents/trigger` | Trigger manual black box incident recording |
| `POST` | `/api/sos/emergency` | Dispatch emergency GSM SMS alert |
| `GET` | `/api/reports/{event_id}` | View HTML Black Box incident report |

---

## 📄 License
This project is licensed under the Apache 2.0 License - see the `LICENSE` file for details.
