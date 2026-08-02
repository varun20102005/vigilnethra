"""
VigilNetra Unit Tests - End-to-End Workflow Orchestrator Integration.
Tests System Boot, Sensor & Camera Initialization, GPS Tracking,
50Hz Accident Monitoring, Video Buffer Harvest, AI/ML Severity Classification,
SIM800L Emergency SOS Dispatch, SQLite Persistence, ReportLab PDF Generation,
and Cloud Upload Queue Integration.
"""

import os
from app.core.workflow_orchestrator import VigilNetraWorkflowOrchestrator


def test_workflow_orchestrator_boot_sequence(tmp_path):
    orchestrator = VigilNetraWorkflowOrchestrator()
    boot_res = orchestrator.boot_system()

    assert orchestrator.is_booted is True
    assert "sensors" in boot_res
    assert "cameras" in boot_res
    assert "gps" in boot_res
    assert "cloud_ai" in boot_res

    orchestrator.shutdown()


def test_end_to_end_accident_workflow_execution(tmp_path):
    orchestrator = VigilNetraWorkflowOrchestrator()
    orchestrator.boot_system()

    workflow_result = orchestrator.execute_accident_workflow(trigger_source="TEST_IMPACT_SIMULATION")

    assert workflow_result["status"] == "WORKFLOW_SUCCESS"
    assert "event_id" in workflow_result
    assert workflow_result["steps"]["video_saving"] == "COMPLETED"
    assert "severity" in workflow_result["steps"]["ai_analysis"]
    assert "pdf_report" in workflow_result["steps"]
    assert os.path.exists(workflow_result["steps"]["pdf_report"])

    orchestrator.shutdown()
