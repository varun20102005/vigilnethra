"""
VigilNetra Unit Tests - Open3D Stereo Perception & 3D Incident Analysis.
Tests Disparity/Depth map computation, 3D point cloud generation,
Distance estimation, Deformation depth, Impact Direction, PLY file export, and Heatmap rendering.
"""

import os
import cv2
import numpy as np
from app.ai.pointcloud_perception import (
    Open3DStereoPerception, StereoDepthEngine, DeformationAndImpactAnalyzer
)


def test_stereo_depth_engine():
    engine = StereoDepthEngine()
    left = np.zeros((360, 640, 3), dtype=np.uint8)
    right = np.zeros((360, 640, 3), dtype=np.uint8)

    cv2.rectangle(left, (200, 100), (350, 250), (255, 255, 255), -1)
    cv2.rectangle(right, (188, 100), (338, 250), (255, 255, 255), -1)

    disp, depth_m = engine.compute_disparity_and_depth(left, right)
    assert disp.shape == (360, 640)
    assert depth_m.shape == (360, 640)

    heatmap = engine.generate_depth_visualization(disp)
    assert heatmap.shape == (360, 640, 3)


def test_deformation_and_impact_analyzer():
    p1 = np.array([[0, 0, 10], [1, 1, 10], [2, 2, 10]], dtype=np.float32)
    p2 = np.array([[0.2, 0.1, 10.1], [1.2, 1.1, 10.1], [2.2, 2.1, 10.1]], dtype=np.float32)

    def_cm, direction, angle = DeformationAndImpactAnalyzer.calculate_deformation_and_impact(p1, p2)
    assert def_cm > 0.0
    assert direction in ["FRONT", "FRONT_LEFT", "FRONT_RIGHT", "SIDE_LEFT", "SIDE_RIGHT", "REAR"]
    assert isinstance(angle, float)


def test_open3d_stereo_perception_pipeline(tmp_path):
    output_dir = tmp_path / "ply_test"
    perception = Open3DStereoPerception(output_ply_dir=str(output_dir))

    heatmap, payload = perception.process_stereo_frames(save_ply=True)
    assert heatmap.shape == (360, 640, 3)
    assert payload.closest_object_distance_m > 0.0
    assert payload.ply_export_path is not None
    assert os.path.exists(payload.ply_export_path)
