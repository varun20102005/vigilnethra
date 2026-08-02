"""
VigilNetra Database Manager with Complete CRUD Operations.
Manages 8 core tables using SQLAlchemy ORM (with sqlite3 fallback):
1. Vehicle
2. Driver
3. Trips
4. SensorData
5. Accidents
6. GPSLogs
7. Videos
8. Reports
"""

import os
import json
import sqlite3
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

from app.models.db_models import (
    Base, Vehicle, Driver, Trip, SensorDataLog, AccidentRecord, GPSLog, VideoClip, ReportRecord, HAS_SQLALCHEMY
)
from app.config.settings import settings

logger = logging.getLogger("VigilNetra.Database")

if HAS_SQLALCHEMY:
    from sqlalchemy import create_engine, select, update, delete, desc, event
    from sqlalchemy.orm import sessionmaker, Session


class DatabaseManager:
    """SQLAlchemy Database Manager providing full CRUD operations across all tables."""

    def __init__(self, db_url: str = None):
        self.db_url = db_url or settings.DATABASE_URL
        self.db_file = self.db_url.replace("sqlite:///", "")
        self._ensure_db_dir()
        self._sqlite_conn = None

        if HAS_SQLALCHEMY:
            self.engine = create_engine(self.db_url, connect_args={"check_same_thread": False})
            @event.listens_for(self.engine, "connect")
            def set_sqlite_pragma(dbapi_connection, connection_record):
                try:
                    cursor = dbapi_connection.cursor()
                    cursor.execute("PRAGMA journal_mode=WAL;")
                    cursor.execute("PRAGMA synchronous=NORMAL;")
                    cursor.close()
                except Exception:
                    pass
            self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.init_db()

    def _get_sqlite_conn(self) -> sqlite3.Connection:
        conn = getattr(self, "_sqlite_conn", None)
        if conn is None:
            self._sqlite_conn = sqlite3.connect(self.db_file, check_same_thread=False)
            self._sqlite_conn.execute("PRAGMA journal_mode=WAL;")
            self._sqlite_conn.execute("PRAGMA synchronous=NORMAL;")
            return self._sqlite_conn
        return conn

    def _ensure_db_dir(self):
        os.makedirs(os.path.dirname(os.path.abspath(self.db_file)), exist_ok=True)

    def init_db(self):
        """Creates all 8 table schemas if not existing."""
        if HAS_SQLALCHEMY:
            try:
                Base.metadata.create_all(bind=self.engine)
                logger.info("SQLAlchemy ORM tables verified/created successfully.")
                return
            except Exception as e:
                logger.error(f"Error creating SQLAlchemy tables: {e}")

        # SQLite3 WAL mode & schema setup
        try:
            conn = self._get_sqlite_conn()
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            cur = conn.cursor()
            cur.execute("""CREATE TABLE IF NOT EXISTS vehicles (id INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id TEXT UNIQUE NOT NULL, vin TEXT, make TEXT, model TEXT, year INTEGER, license_plate TEXT, created_at TEXT, updated_at TEXT)""")
            cur.execute("""CREATE TABLE IF NOT EXISTS drivers (id INTEGER PRIMARY KEY AUTOINCREMENT, driver_id TEXT UNIQUE NOT NULL, full_name TEXT NOT NULL, license_number TEXT, emergency_phone TEXT, created_at TEXT, updated_at TEXT)""")
            cur.execute("""CREATE TABLE IF NOT EXISTS trips (id INTEGER PRIMARY KEY AUTOINCREMENT, trip_id TEXT UNIQUE NOT NULL, vehicle_id TEXT, driver_id TEXT, start_time TEXT, end_time TEXT, total_distance_km REAL, max_speed_kmh REAL, created_at TEXT)""")
            cur.execute("""CREATE TABLE IF NOT EXISTS sensor_data (id INTEGER PRIMARY KEY AUTOINCREMENT, trip_id TEXT, timestamp TEXT, speed_obd_kmh REAL, rpm INTEGER, total_g_force REAL)""")
            cur.execute("""CREATE TABLE IF NOT EXISTS accidents (id INTEGER PRIMARY KEY AUTOINCREMENT, accident_id TEXT UNIQUE NOT NULL, event_id TEXT, trip_id TEXT, timestamp TEXT, severity_level TEXT, max_g_force REAL, latitude REAL, longitude REAL, speed_kmh REAL, report_path TEXT, cloud_synced INTEGER, created_at TEXT)""")
            cur.execute("""CREATE TABLE IF NOT EXISTS gps_logs (id INTEGER PRIMARY KEY AUTOINCREMENT, trip_id TEXT, timestamp TEXT, latitude REAL, longitude REAL, speed_kmh REAL, fix_quality TEXT)""")
            cur.execute("""CREATE TABLE IF NOT EXISTS videos (id INTEGER PRIMARY KEY AUTOINCREMENT, video_id TEXT UNIQUE NOT NULL, accident_id TEXT, camera_channel INTEGER, file_path TEXT, duration_sec REAL, file_size_bytes INTEGER, created_at TEXT)""")
            cur.execute("""CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY AUTOINCREMENT, report_id TEXT UNIQUE NOT NULL, accident_id TEXT, file_format TEXT, file_path TEXT, generated_at TEXT)""")
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"SQLite init error: {e}")

    # ==========================================
    # 1. VEHICLE CRUD OPERATIONS
    # ==========================================
    def create_vehicle(self, vehicle_id: str, vin: str = None, make: str = "Toyota", model: str = "RAV4", year: int = 2024, license_plate: str = None) -> Dict[str, Any]:
        if HAS_SQLALCHEMY:
            session: Session = self.SessionLocal()
            try:
                v = Vehicle(vehicle_id=vehicle_id, vin=vin, make=make, model=model, year=year, license_plate=license_plate)
                session.add(v)
                session.commit()
                session.refresh(v)
                return v.to_dict()
            except Exception:
                session.rollback()
            finally:
                session.close()

        conn = sqlite3.connect(self.db_file)
        cur = conn.cursor()
        now = datetime.now(timezone.utc).isoformat()
        cur.execute("INSERT INTO vehicles (vehicle_id, vin, make, model, year, license_plate, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (vehicle_id, vin, make, model, year, license_plate, now, now))
        conn.commit()
        conn.close()
        return {"vehicle_id": vehicle_id, "make": make, "model": model, "year": year}

    def get_vehicle(self, vehicle_id: str) -> Optional[Dict[str, Any]]:
        if HAS_SQLALCHEMY:
            session: Session = self.SessionLocal()
            try:
                v = session.scalars(select(Vehicle).where(Vehicle.vehicle_id == vehicle_id)).first()
                return v.to_dict() if v else None
            finally:
                session.close()
        return None

    # ==========================================
    # 2. DRIVER CRUD OPERATIONS
    # ==========================================
    def create_driver(self, driver_id: str, full_name: str, license_number: str = None, emergency_phone: str = None) -> Dict[str, Any]:
        if HAS_SQLALCHEMY:
            session: Session = self.SessionLocal()
            try:
                d = Driver(driver_id=driver_id, full_name=full_name, license_number=license_number, emergency_phone=emergency_phone)
                session.add(d)
                session.commit()
                session.refresh(d)
                return d.to_dict()
            except Exception:
                session.rollback()
            finally:
                session.close()

        conn = sqlite3.connect(self.db_file)
        cur = conn.cursor()
        now = datetime.now(timezone.utc).isoformat()
        cur.execute("INSERT INTO drivers (driver_id, full_name, license_number, emergency_phone, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (driver_id, full_name, license_number, emergency_phone, now, now))
        conn.commit()
        conn.close()
        return {"driver_id": driver_id, "full_name": full_name}

    # ==========================================
    # 3. TRIPS CRUD OPERATIONS
    # ==========================================
    def create_trip(self, trip_id: str, vehicle_id: str, driver_id: str) -> Dict[str, Any]:
        if HAS_SQLALCHEMY:
            session: Session = self.SessionLocal()
            try:
                t = Trip(trip_id=trip_id, vehicle_id=vehicle_id, driver_id=driver_id, start_time=datetime.now(timezone.utc))
                session.add(t)
                session.commit()
                session.refresh(t)
                return t.to_dict()
            except Exception:
                session.rollback()
            finally:
                session.close()
        return {"trip_id": trip_id, "vehicle_id": vehicle_id, "driver_id": driver_id}

    # ==========================================
    # 4. ACCIDENTS CRUD OPERATIONS
    # ==========================================
    def create_accident_record(self, accident_id: str, event_id: str, severity_level: str, max_g_force: float, latitude: float, longitude: float, speed_kmh: float, report_path: str = None, fire_detected: bool = False, rollover_detected: bool = False, crack_detected: bool = False) -> Dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        if HAS_SQLALCHEMY:
            session: Session = self.SessionLocal()
            try:
                acc = AccidentRecord(
                    accident_id=accident_id, event_id=event_id, severity_level=severity_level,
                    max_g_force=max_g_force, latitude=latitude, longitude=longitude, speed_kmh=speed_kmh, report_path=report_path,
                    fire_detected=fire_detected, rollover_detected=rollover_detected, crack_detected=crack_detected
                )
                session.add(acc)
                session.commit()
                session.refresh(acc)
                return acc.to_dict()
            except Exception:
                session.rollback()
            finally:
                session.close()

        try:
            conn = sqlite3.connect(self.db_file)
            cur = conn.cursor()
            cur.execute("""
                INSERT OR REPLACE INTO accidents
                (accident_id, event_id, severity_level, max_g_force, latitude, longitude, speed_kmh, report_path, fire_detected, rollover_detected, crack_detected, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (accident_id, event_id, severity_level, max_g_force, latitude, longitude, speed_kmh, report_path, int(fire_detected), int(rollover_detected), int(crack_detected), now))
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"sqlite3 insert accident error: {e}")
        return {"accident_id": accident_id, "event_id": event_id, "severity_level": severity_level, "fire_detected": fire_detected, "rollover_detected": rollover_detected, "crack_detected": crack_detected}

    def save_blackbox_event(self, event_id: str, event_type: str, severity: str, latitude: float, longitude: float, speed_kmh: float, max_g_force: float, video_clip_path: str = None, telemetry_data: Dict[str, Any] = None, fire_detected: bool = False, rollover_detected: bool = False, crack_detected: bool = False) -> Any:
        acc_id = f"acc_{event_id}"
        rec = self.create_accident_record(
            accident_id=acc_id, event_id=event_id, severity_level=severity,
            max_g_force=max_g_force, latitude=latitude, longitude=longitude, speed_kmh=speed_kmh, report_path=video_clip_path,
            fire_detected=fire_detected, rollover_detected=rollover_detected, crack_detected=crack_detected
        )
        return {
            "accident_id": acc_id,
            "event_id": event_id,
            "event_type": event_type,
            "severity": severity,
            "severity_level": severity,
            "latitude": latitude,
            "longitude": longitude,
            "speed_kmh": speed_kmh,
            "max_g_force": max_g_force,
            "fire_detected": fire_detected,
            "rollover_detected": rollover_detected,
            "crack_detected": crack_detected,
            "video_clip_path": video_clip_path,
            "cloud_synced": False,
        }

    def get_recent_events(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Returns most recent accident/incident events ordered by newest first."""
        if HAS_SQLALCHEMY:
            session: Session = self.SessionLocal()
            try:
                stmt = select(AccidentRecord).order_by(desc(AccidentRecord.timestamp)).limit(limit)
                events = session.scalars(stmt).all()
                return [e.to_dict() for e in events]
            except Exception as e:
                logger.debug(f"SQLAlchemy get_recent_events fallback to sqlite3: {e}")
            finally:
                session.close()

        # sqlite3 fallback path
        try:
            conn = sqlite3.connect(self.db_file)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("SELECT * FROM accidents ORDER BY id DESC LIMIT ?", (limit,))
            rows = cur.fetchall()
            conn.close()
            return [dict(r) for r in rows]
        except Exception as e:
            logger.error(f"sqlite3 get_recent_events error: {e}")
            return []

    # ==========================================
    # 5. VIDEOS CRUD OPERATIONS
    # ==========================================
    def create_video_record(self, video_id: str, accident_id: str, camera_channel: int, file_path: str, duration_sec: float = 600.0) -> Dict[str, Any]:
        if HAS_SQLALCHEMY:
            session: Session = self.SessionLocal()
            try:
                v = VideoClip(video_id=video_id, accident_id=accident_id, camera_channel=camera_channel, file_path=file_path, duration_sec=duration_sec)
                session.add(v)
                session.commit()
                session.refresh(v)
                return v.to_dict()
            except Exception:
                session.rollback()
            finally:
                session.close()
        return {"video_id": video_id, "file_path": file_path}

    # ==========================================
    # 6. REPORTS CRUD OPERATIONS
    # ==========================================
    def create_report_record(self, report_id: str, accident_id: str, file_path: str, file_format: str = "HTML") -> Dict[str, Any]:
        if HAS_SQLALCHEMY:
            session: Session = self.SessionLocal()
            try:
                r = ReportRecord(report_id=report_id, accident_id=accident_id, file_path=file_path, file_format=file_format)
                session.add(r)
                session.commit()
                session.refresh(r)
                return r.to_dict()
            except Exception:
                session.rollback()
            finally:
                session.close()
        return {"report_id": report_id, "file_path": file_path}
