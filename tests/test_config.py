"""
VigilNetra Unit Tests - Configuration Manager.
"""

from app.config.settings import settings


def test_settings_default_values():
    assert settings.PROJECT_NAME == "VigilNetra Automotive Black Box"
    assert settings.PORT == 8000
    assert settings.CAMERA_FPS > 0
    assert settings.IMU_IMPACT_THRESHOLD_G >= 1.0
