"""Fail-closed bbox bounds tests for lab_items._normalize_bbox."""
from lab_items import _normalize_bbox


def test_in_bounds_pixel_box_kept_and_normalized():
    raw, norm = _normalize_bbox([10, 20, 250, 200], width=500, height=400)
    assert raw == [10.0, 20.0, 250.0, 200.0]
    assert norm == [0.02, 0.05, 0.5, 0.5]


def test_normalized_input_unchanged():
    raw, norm = _normalize_bbox([0.25, 0.5, 0.75, 1.0], width=500, height=400)
    assert raw == [0.25, 0.5, 0.75, 1.0]
    assert norm == [0.25, 0.5, 0.75, 1.0]


def test_exactly_at_frame_edges_is_valid():
    raw, norm = _normalize_bbox([0, 0, 500, 400], width=500, height=400)
    assert raw == [0.0, 0.0, 500.0, 400.0]
    assert norm == [0.0, 0.0, 1.0, 1.0]


def test_out_of_frame_pixel_boxes_are_rejected_not_clamped():
    # Observed in dev reports: 500x285 image with VLM boxes beyond height/width.
    for box in ([480, 320, 550, 400], [420, 360, 500, 430], [600, 200, 700, 300], [50, 400, 150, 450]):
        raw, norm = _normalize_bbox(box, width=500, height=285)
        assert raw == [] and norm == [], box


def test_negative_pixel_coordinates_are_rejected():
    raw, norm = _normalize_bbox([-10, 20, 100, 120], width=500, height=400)
    assert raw == [] and norm == []


def test_invalid_or_degenerate_boxes_stay_empty():
    for box in ([], None, [1, 2, 3], [30, 40, 10, 50], [10, 10, 10, 20], [float("nan"), 0, 10, 10]):
        raw, norm = _normalize_bbox(box, width=500, height=400)
        assert raw == [] and norm == []


def test_near_bottom_edge_inside_frame_keeps_valid_norm():
    raw, norm = _normalize_bbox([380, 220, 450, 280], width=500, height=285)
    assert raw == [380.0, 220.0, 450.0, 280.0]
    assert norm[1] > 0.7 and 0.98 < norm[3] < 1.0 and norm[1] < norm[3]
