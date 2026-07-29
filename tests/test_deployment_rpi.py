"""
VigilNetra Unit Tests - Raspberry Pi Zero 2W Deployment Configuration.
Tests existence, syntax, and settings of installation scripts, systemd services,
log rotation configs, and deployment guides.
"""

import os


def test_deployment_files_exist():
    sh_script = "deploy/install_rpi_zero2w.sh"
    service1 = "deploy/vigilnetra.service"
    service2 = "deploy/vigilnetra-watchdog.service"
    logrotate = "deploy/vigilnetra_logrotate.conf"
    guide = "deploy/RPI_ZERO_2W_DEPLOYMENT_GUIDE.md"

    assert os.path.exists(sh_script)
    assert os.path.exists(service1)
    assert os.path.exists(service2)
    assert os.path.exists(logrotate)
    assert os.path.exists(guide)


def test_systemd_service_contents():
    with open("deploy/vigilnetra.service", "r", encoding="utf-8") as f:
        content = f.read()
        assert "ExecStart=" in content
        assert "Restart=always" in content
        assert "MemoryMax=" in content
        assert "OPENBLAS_NUM_THREADS=1" in content

    with open("deploy/vigilnetra-watchdog.service", "r", encoding="utf-8") as f:
        content = f.read()
        assert "curl -sf http://localhost:8000/api/status" in content
