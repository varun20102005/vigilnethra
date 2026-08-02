"""
VigilNetra System Health Monitor.
Queries CPU usage, RAM memory, disk space, CPU temperature (Raspberry Pi/Linux),
and thread status.
"""

import os
try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False
import time
import threading
import logging
from app.models.telemetry import SystemHealth

logger = logging.getLogger("VigilNetra.SystemHealth")

_start_time = time.time()


def get_cpu_temp() -> float:
    """Reads CPU temperature on Raspberry Pi or Linux system."""
    temp = 45.0  # Default fallback
    try:
        if os.path.exists("/sys/class/thermal/thermal_zone0/temp"):
            with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
                temp = float(f.read().strip()) / 1000.0
        elif HAS_PSUTIL and hasattr(psutil, "sensors_temperatures"):
            temps = psutil.sensors_temperatures()
            if "cpu_thermal" in temps:
                temp = temps["cpu_thermal"][0].current
            elif "coretemp" in temps:
                temp = temps["coretemp"][0].current
    except Exception as e:
        logger.debug(f"Thermal sensor read exception ({e}), returning default 45.0C.")
    return round(temp, 1)


_last_cpu_check = 0.0
_cached_cpu_percent = 12.5

def get_system_health(camera_active: bool = True, gps_active: bool = True, gsm_active: bool = True) -> SystemHealth:
    """Returns current system resource health metrics."""
    global _last_cpu_check, _cached_cpu_percent
    now = time.time()
    if now - _last_cpu_check > 5.0:
        if HAS_PSUTIL:
            try:
                _cached_cpu_percent = psutil.cpu_percent(interval=None)
            except Exception:
                pass
        _last_cpu_check = now

    cpu_percent = _cached_cpu_percent
    mem_percent = psutil.virtual_memory().percent if HAS_PSUTIL else 35.0
    disk_percent = psutil.disk_usage('/').percent if HAS_PSUTIL else 22.0

    return SystemHealth(
        cpu_usage_percent=round(cpu_percent, 1),
        memory_usage_percent=round(mem_percent, 1),
        disk_usage_percent=round(disk_percent, 1),
        cpu_temp_c=get_cpu_temp(),
        uptime_seconds=round(time.time() - _start_time, 1),
        active_threads=threading.active_count(),
        camera_active=camera_active,
        gps_active=gps_active,
        gsm_active=gsm_active
    )
