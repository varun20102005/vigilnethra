"""
conftest.py — Shared pytest fixtures and global test setup.

Fixes the persistent MagicMock TypeError in fusion.py:
  fusion.py line 79: `val > 32767` fails when smbus2.SMBus.read_i2c_block_data()
  returns a MagicMock instead of a list of ints.

This conftest patches smbus2 at the sys.modules level BEFORE any test module
imports app code, ensuring the SMBus mock always returns a proper 14-byte
integer list from read_i2c_block_data().
"""
import sys
from unittest.mock import MagicMock

# ── Build a fully-typed smbus2 mock ──────────────────────────────────────────
_ACCEL_GYRO_BYTES = [0x00, 0x00,   # ax: 0
                     0x00, 0x00,   # ay: 0
                     0x10, 0x00,   # az: 4096 raw → 1.0 g (8g range)
                     0x00, 0x00,   # temp (ignored)
                     0x00, 0x00,   # gx: 0
                     0x00, 0x00,   # gy: 0
                     0x00, 0x00]   # gz: 0

_mock_smbus_instance = MagicMock()
_mock_smbus_instance.read_i2c_block_data.return_value = _ACCEL_GYRO_BYTES
_mock_smbus_instance.read_byte_data.return_value = 0
_mock_smbus_instance.write_byte_data.return_value = None
_mock_smbus_instance.read_word_data.return_value = 0

_mock_smbus2 = MagicMock()
_mock_smbus2.SMBus.return_value = _mock_smbus_instance

_mock_smbus = MagicMock()
_mock_smbus.SMBus.return_value = _mock_smbus_instance

# Inject early — BEFORE any app module is imported
if 'smbus2' not in sys.modules:
    sys.modules['smbus2'] = _mock_smbus2
else:
    # Already injected; update the return value so read_i2c_block_data is typed
    sys.modules['smbus2'].SMBus.return_value.read_i2c_block_data.return_value = _ACCEL_GYRO_BYTES

if 'smbus' not in sys.modules:
    sys.modules['smbus'] = _mock_smbus
else:
    sys.modules['smbus'].SMBus.return_value.read_i2c_block_data.return_value = _ACCEL_GYRO_BYTES

# ── Other standard hardware stubs ────────────────────────────────────────────
for _mod in ['RPi', 'RPi.GPIO', 'obd', 'serial']:
    if _mod not in sys.modules:
        sys.modules[_mod] = MagicMock()
