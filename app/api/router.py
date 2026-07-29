"""
VigilNetra FastAPI API Router & Endpoint Handlers.
Exposes REST endpoints, streaming video feeds, telemetry polling, and multi-camera black box controls.
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse, FileResponse, HTMLResponse, Response
from typing import List, Dict, Any, Optional

from app.models.telemetry import TelemetryPacket, SystemHealth
from app.camera.camera_stream import MultiCameraManager
from app.camera.ring_buffer import TenMinuteRollingBuffer
from app.sensor.fusion import SensorFusionEngine
from app.sensor.obd_reader import OBDReader
from app.sensor.gpio_controller import GPIOController
from app.gps.gps_tracker import UBloxNEOM8NGPSTracker
from app.gsm.cellular_modem import GSMSOSEngine
from app.ai.accident_detector import AIAccidentDetector
from app.ai.severity_model import AccidentSeverityPredictor, MLModelTrainingPipeline, AccidentFeatureInput
from app.ai.drowsiness_detector import DrowsinessDetector
from app.ai.pointcloud_perception import Open3DStereoPerception
from app.cloud.firebase_sync import FirebaseSyncManager
from app.cloud.mqtt_client import MQTTTelemetryClient
from app.database.db_manager import DatabaseManager
from app.reports.report_generator import IncidentReportGenerator
from app.utils.system_health import get_system_health

api_router = APIRouter(prefix="/api")

# Hardware & Module Service Singletons
camera_manager = MultiCameraManager(num_cameras=4, fps=15)
camera_manager.start_all()

ring_buffer = TenMinuteRollingBuffer(camera_manager=camera_manager)
ring_buffer.start()

sensor_fusion = SensorFusionEngine()
sensor_fusion.start()

obd = OBDReader()
gpio = GPIOController()

gps = UBloxNEOM8NGPSTracker()
gps.start()

gsm = GSMSOSEngine()

ai_accident_detector = AIAccidentDetector()
ml_severity_predictor = AccidentSeverityPredictor()
open3d_stereo = Open3DStereoPerception()
dms = DrowsinessDetector()
firebase = FirebaseSyncManager()
mqtt = MQTTTelemetryClient()
db = DatabaseManager()
report_gen = IncidentReportGenerator()


@api_router.get("/status", response_model=SystemHealth)
def get_status():
    """Returns current edge hardware health & module operating states."""
    return get_system_health()


@api_router.post("/ml/predict_severity")
def predict_ml_accident_severity(input_data: AccidentFeatureInput):
    """Predicts 5-class accident severity (No Accident, Minor, Moderate, Major, Fatal) using ML model."""
    result = ml_severity_predictor.predict_severity(input_data)
    if hasattr(result, "model_dump"):
        return result.model_dump()
    return result.dict()


@api_router.post("/ml/train_models")
def train_ml_severity_models():
    """Executes synthetic dataset generation, trains Random Forest & XGBoost classifiers, and evaluates metrics."""
    pipeline = MLModelTrainingPipeline()
    metrics = pipeline.run_pipeline()
    return metrics


@api_router.get("/open3d/stereo_depth")
def get_open3d_stereo_analysis(cam_left: int = 1, cam_right: int = 2):
    """Processes Stereo Camera feeds (Cam 1 & Cam 2) using Open3D & OpenCV StereoSGBM."""
    left_frame = camera_manager.get_camera_frame(cam_left)
    right_frame = camera_manager.get_camera_frame(cam_right)
    _, payload = open3d_stereo.process_stereo_frames(left_frame, right_frame, save_ply=True)
    if hasattr(payload, "model_dump"):
        return payload.model_dump()
    return payload.dict()


@api_router.get("/ai/accident_detection")
def get_ai_accident_analysis(camera_id: int = 1):
    """Runs AI Vision Accident Detection (Collision, Rollover, Fire, Smoke, Windshield Cracks, Pedestrians) on camera feed."""
    frame = camera_manager.get_camera_frame(camera_id)
    _, payload = ai_accident_detector.detect_accidents(frame)
    if hasattr(payload, "model_dump"):
        return payload.model_dump()
    return payload.dict()


@api_router.get("/gps/live")
def get_live_gps_telemetry():
    """Returns current u-blox NEO-M8N GPS telemetry dict."""
    return gps.get_gps_dict()


@api_router.get("/sensors/fusion")
def get_sensor_fusion_data():
    """Returns current sensor fusion telemetry dict (MPU6050 + GPIO Impact/Tilt + Event Detection)."""
    return sensor_fusion.get_telemetry_dict()


@api_router.get("/telemetry/live", response_model=TelemetryPacket)
def get_live_telemetry():
    """Returns real-time vehicle telemetry packet."""
    gps_data = gps.get_gps_dict()
    obd_data = obd.read_metrics()
    fusion_data = sensor_fusion.get_telemetry_dict()

    packet = TelemetryPacket()
    packet.gps.latitude = gps_data.get("latitude", 37.7749)
    packet.gps.longitude = gps_data.get("longitude", -122.4194)
    packet.gps.speed_kmh = gps_data.get("speed_kmh", 0.0)
    packet.gps.altitude = gps_data.get("altitude_m", 15.0)
    packet.gps.heading = gps_data.get("heading_deg", 0.0)
    packet.gps.satellites = gps_data.get("satellites_connected", 8)
    packet.gps.fix_status = gps_data.get("fix_quality", "3D Fix")

    packet.sensors.speed_obd_kmh = obd_data.get("speed_obd_kmh", 0.0)
    packet.sensors.rpm = obd_data.get("rpm", 0)
    packet.sensors.coolant_temp_c = obd_data.get("coolant_temp_c", 85.0)
    packet.sensors.fuel_level_percent = obd_data.get("fuel_level_percent", 75.0)
    packet.sensors.g_force_x = fusion_data.get("accel_x_g", 0.0)
    packet.sensors.g_force_y = fusion_data.get("accel_y_g", 0.0)
    packet.sensors.g_force_z = fusion_data.get("accel_z_g", 1.0)
    packet.sensors.total_g_force = fusion_data.get("total_g_force", 1.0)
    packet.sensors.roll_deg = fusion_data.get("roll_deg", 0.0)
    packet.sensors.pitch_deg = fusion_data.get("pitch_deg", 0.0)

    mqtt.publish_telemetry(packet.model_dump())

    # Check automatic crash detection trigger
    if fusion_data.get("event_collision", False):
        gpio.trigger_buzzer()

    return packet


from concurrent.futures import ThreadPoolExecutor
_sse_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="sse_sensor")


@api_router.get(
    "/telemetry/stream",
    summary="SSE real-time telemetry stream",
    description=(
        "Server-Sent Events endpoint. Pushes a 'telemetry' event every second "
        "containing the same TelemetryPacket JSON as /telemetry/live. "
        "The dashboard JS connects here first; falls back to REST polling on error."
    ),
    tags=["Telemetry"],
)
async def stream_telemetry():
    """SSE endpoint: sends named 'telemetry' events at ~1 Hz to connected dashboards."""
    import asyncio
    import json as _json

    async def _event_generator():
        loop = asyncio.get_event_loop()
        while True:
            try:
                # Run blocking sensor reads off the async event loop
                gps_data, obd_data, fusion_data = await loop.run_in_executor(
                    _sse_executor,
                    lambda: (gps.get_gps_dict(), obd.read_metrics(), sensor_fusion.get_telemetry_dict())
                )

                packet = TelemetryPacket()
                packet.gps.latitude          = gps_data.get("latitude", 37.7749)
                packet.gps.longitude         = gps_data.get("longitude", -122.4194)
                packet.gps.speed_kmh         = gps_data.get("speed_kmh", 0.0)
                packet.gps.altitude          = gps_data.get("altitude_m", 15.0)
                packet.gps.heading           = gps_data.get("heading_deg", 0.0)
                packet.gps.satellites        = gps_data.get("satellites_connected", 8)
                packet.gps.fix_status        = gps_data.get("fix_quality", "3D Fix")

                packet.sensors.speed_obd_kmh       = obd_data.get("speed_obd_kmh", 0.0)
                packet.sensors.rpm                 = obd_data.get("rpm", 0)
                packet.sensors.coolant_temp_c      = obd_data.get("coolant_temp_c", 85.0)
                packet.sensors.fuel_level_percent  = obd_data.get("fuel_level_percent", 75.0)
                packet.sensors.g_force_x           = fusion_data.get("accel_x_g", 0.0)
                packet.sensors.g_force_y           = fusion_data.get("accel_y_g", 0.0)
                packet.sensors.g_force_z           = fusion_data.get("accel_z_g", 1.0)
                packet.sensors.total_g_force       = fusion_data.get("total_g_force", 1.0)
                packet.sensors.roll_deg             = fusion_data.get("roll_deg", 0.0)
                packet.sensors.pitch_deg            = fusion_data.get("pitch_deg", 0.0)

                payload = _json.dumps(packet.model_dump())
                yield f"event: telemetry\ndata: {payload}\n\n"
            except Exception:  # never crash the stream on transient sensor errors
                yield "event: error\ndata: {}\n\n"
            await asyncio.sleep(1.0)

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@api_router.get("/video/feed")
def get_video_feed(camera_id: Optional[int] = None):
    """Streams live MJPEG camera feed (camera_id=1..4 or Quad-View matrix if omitted)."""
    return StreamingResponse(
        camera_manager.generate_mjpeg_stream(camera_id=camera_id),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


@api_router.get("/incidents")
def get_incidents():
    """Returns list of stored black box crash & incident records."""
    return db.get_recent_events()


@api_router.post("/incidents/trigger")
def trigger_manual_incident(background_tasks: BackgroundTasks):
    """
    Triggers the complete End-to-End Accident Workflow:
    Detect Accident -> Save 5m pre/post Video -> AI Report & ML Severity -> SIM800L SOS -> Database -> PDF Report -> Cloud Upload
    """
    from app.core.workflow_orchestrator import get_orchestrator
    orchestrator = get_orchestrator()
    if not orchestrator.is_booted:
        orchestrator.boot_system()

    workflow_result = orchestrator.execute_accident_workflow(trigger_source="MANUAL_API_TRIGGER")
    return workflow_result


@api_router.post("/sos/emergency")
def trigger_emergency_sos():
    """Dispatches emergency SOS SMS alert and voice call via SIM800L GSM modem."""
    gps_data = gps.get_gps_dict()
    gpio.trigger_buzzer(duration_sec=3.0, pulses=5)
    sos_result = gsm.dispatch_emergency_sos(
        latitude=gps_data.get("latitude", 0.0),
        longitude=gps_data.get("longitude", 0.0),
        speed_kmh=gps_data.get("speed_kmh", 0.0),
        severity="CRITICAL",
        make_call=True
    )

    return sos_result


@api_router.get("/reports/{event_id}")
def view_incident_report(event_id: str):
    """Serves the generated HTML Black Box report for specified incident ID."""
    import os
    safe_event_id = os.path.basename(event_id).replace("..", "")
    report_file = os.path.abspath(os.path.join("reports", f"report_{safe_event_id}.html"))
    if os.path.exists(report_file) and report_file.startswith(os.path.abspath("reports")):
        return FileResponse(report_file, media_type="text/html")
    else:
        raise HTTPException(status_code=404, detail="Incident report not found.")


@api_router.get("/reports/{event_id}/pdf")
def download_incident_pdf_report(event_id: str):
    """Serves/downloads the generated PDF Black Box report for specified incident ID."""
    import os
    safe_event_id = os.path.basename(event_id).replace("..", "")
    pdf_file = os.path.abspath(os.path.join("reports/pdf", f"report_{safe_event_id}.pdf"))
    if os.path.exists(pdf_file) and pdf_file.startswith(os.path.abspath("reports")):
        return FileResponse(pdf_file, media_type="application/pdf", filename=f"vigilnetra_report_{safe_event_id}.pdf")
    else:
        raise HTTPException(status_code=404, detail="PDF incident report not found.")
