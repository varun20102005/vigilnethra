# 🍓 VigilNetra - Raspberry Pi Zero 2W Complete Deployment Guide

This guide provides step-by-step instructions to deploy **VigilNetra AI Automotive Black Box** on the **Raspberry Pi Zero 2W** (Quad-Core 1.0 GHz, 512 MB RAM).

---

## 🛠️ Hardware Requirements & Pinout Wiring

| Hardware Component | Raspberry Pi Zero 2W Pin | Wire Connection | Description |
| :--- | :--- | :--- | :--- |
| **MPU6050 IMU** | Pin 3 (GPIO 2 / SDA) | I2C SDA | Accelerometer & Gyroscope SDA |
| **MPU6050 IMU** | Pin 5 (GPIO 3 / SCL) | I2C SCL | Accelerometer & Gyroscope SCL |
| **u-blox NEO-M8N GPS** | Pin 8 (GPIO 14 / TXD) | UART RXD | GPS Serial Transmit |
| **u-blox NEO-M8N GPS** | Pin 10 (GPIO 15 / RXD) | UART TXD | GPS Serial Receive |
| **SIM800L GSM Modem** | USB-to-UART Adapter (`/dev/ttyUSB0`) | USB Port | Cellular Emergency SMS & Voice Call |
| **Impact Sensor Switch** | Pin 15 (GPIO 22) | Digital IN | Physical Collision Switch |
| **Tilt Sensor Switch** | Pin 16 (GPIO 23) | Digital IN | Physical Rollover Switch |
| **Buzzer Alarm** | Pin 18 (GPIO 24) | Digital OUT | Emergency Audio Buzzer |
| **4x Cameras** | USB Hub / CSI Adapter | USB / CSI | 4 Camera Channels (Front, Cabin, Rear, Side) |

---

## ⚡ 1-Step Automatic Installation

Clone the repository to `/home/pi/vigilnetra` and execute the installer:

```bash
cd /home/pi
git clone https://github.com/vigilnetra/vigilnetra.git
cd vigilnetra
chmod +x deploy/install_rpi_zero2w.sh
./deploy/install_rpi_zero2w.sh
```

---

## 🚀 Optimization Strategies for Raspberry Pi Zero 2W (512 MB RAM)

### 1. Camera Memory Optimization
- **1-Minute Rolling Chunks**: Videos are encoded into rolling 1-minute `.avi` disk chunks in `logs/buffer/` rather than keeping raw uncompressed frames in RAM.
- **Resolution Cap**: Frames auto-scaled to **640x360 @ 15 FPS** for low memory consumption ($< 45\text{MB}$ total camera RAM footprint).

### 2. RAM & Swapfile Optimization
- **1 GB Swap Expansion**: Configured via `dphys-swapfile` to prevent kernel Out-Of-Memory (OOM) killer crashes.
- **Single-Thread CPU Caps**: `OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=1` environment variables set in `vigilnetra.service`.

### 3. Log Rotation
- Configured in `/etc/logrotate.d/vigilnetra` restricting log files (`logs/vigilnetra.log`) to max **10 MB** with 5 compressed rotations.

### 4. Automatic System Recovery Watchdog
- `vigilnetra-watchdog.service` polls `http://localhost:8000/api/status` every 15 seconds. If the main service freezes or crashes, it automatically issues `systemctl restart vigilnetra.service`.

---

## 🔍 System Verification & Status Commands

Check system service status:
```bash
sudo systemctl status vigilnetra.service
```

View live real-time log output:
```bash
tail -f /home/pi/vigilnetra/logs/vigilnetra.log
```

Re-run automated Pytest suite:
```bash
cd /home/pi/vigilnetra
source venv/bin/activate
pytest tests/ -v
```

Access Web Command Center:
```
http://<RASPBERRY_PI_IP>:8000
```
