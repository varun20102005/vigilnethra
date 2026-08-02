#!/bin/bash
# ==============================================================================
# VigilNetra AI Automotive Black Box - Raspberry Pi Zero 2W Installer
# Target Hardware: Raspberry Pi Zero 2W (ARM64 / 512 MB RAM)
# ==============================================================================

set -e

echo "======================================================================"
echo " Starting VigilNetra Installation on Raspberry Pi Zero 2W"
echo "======================================================================"

# 1. System Package Update & Hardware Dependencies
echo "[STEP 1/7] Updating apt repositories and installing core packages..."
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3-pip python3-venv python3-dev \
    libopenblas-dev liblapack-dev libopencv-dev ffmpeg \
    i2c-tools logrotate curl git dphys-swapfile

# 2. Swapfile Optimization (1024 MB Swap for 512MB RAM)
echo "[STEP 2/7] Configuring 1GB Swap Space to prevent Out-Of-Memory crashes..."
sudo sed -i 's/^CONF_SWAPSIZE=.*/CONF_SWAPSIZE=1024/' /etc/dphys-swapfile
sudo /etc/init.d/dphys-swapfile restart

# 3. Hardware Interfaces Configuration (I2C & UART Serial)
echo "[STEP 3/7] Enabling I2C bus and Serial UART hardware interfaces..."
if ! grep -q "dtparam=i2c_arm=on" /boot/config.txt; then
    echo "dtparam=i2c_arm=on" | sudo tee -a /boot/config.txt
fi
if ! grep -q "enable_uart=1" /boot/config.txt; then
    echo "enable_uart=1" | sudo tee -a /boot/config.txt
fi

# 4. Create Virtual Environment & Install Python Dependencies
echo "[STEP 4/7] Creating Python 3 virtual environment and installing dependencies..."
cd /home/pi/vigilnetra
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install -r requirements.txt

# Create required runtime log & report directories
mkdir -p logs/buffer logs/upload_queue reports/clips reports/pdf reports/ply

# 5. Configure Log Rotation
echo "[STEP 5/7] Setting up automatic log rotation rule (max 10MB per file)..."
sudo cp deploy/vigilnetra_logrotate.conf /etc/logrotate.d/vigilnetra
sudo chmod 644 /etc/logrotate.d/vigilnetra

# 6. Install Systemd Auto-Boot & Watchdog Services
echo "[STEP 6/7] Installing Systemd Services (vigilnetra.service & watchdog)..."
sudo cp deploy/vigilnetra.service /etc/systemd/system/
sudo cp deploy/vigilnetra-watchdog.service /etc/systemd/system/

sudo systemctl daemon-reload
sudo systemctl enable vigilnetra.service
sudo systemctl enable vigilnetra-watchdog.service

# 7. Start Services
echo "[STEP 7/7] Starting VigilNetra Service..."
sudo systemctl start vigilnetra.service
sudo systemctl start vigilnetra-watchdog.service

echo "======================================================================"
echo " VigilNetra Installation Complete!"
echo " Web Dashboard: http://$(hostname -I | awk '{print $1}'):8000"
echo " Status Check:  sudo systemctl status vigilnetra.service"
echo " Log Output:   tail -f /home/pi/vigilnetra/logs/vigilnetra.log"
echo "======================================================================"
