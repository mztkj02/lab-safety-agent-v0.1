"""Tests for A3 container baseline evaluator (blank labels -> no_labels; count-level metrics)."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from a3_eval_container_recall import evaluate  # noqa: E402

FIELDS = ["image_id", "image_path", "width", "height", "container_count_gt", "heat_source_count_gt",
          "active_heat_visible", "label_region_visible_for_containers", "risk_types_gt", "notes",
          "annotator", "annotated_at", "annotation_status"]


def write_labels(tmp_path, rows):
    p = tmp_path / "labels.csv"
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    return p


def test_blank_template_returns_no_labels_without_metrics(tmp_path):
    p = write_labels(tmp_path, [{"image_id": "img1", "image_path": "data/real_ehs_curated/img1.jpeg",
                                 "width": 100, "height": 100, "annotation_status": "blank_template_not_labeled"}])
    r = evaluate(p, tmp_path / "missing_baseline.json")  # baseline should not even be read
    assert r["status"] == "no_labels" and r["labeled_rows"] == 0 and r["metrics"] is None


def test_count_level_metrics_from_filled_labels(tmp_path):
    # baseline: lab lane image1 has 2 container/0 heat, image2 has 0/0; proxy image1 has 3, image2 1
    base = {"lanes": {
        "lab_items_yolo": {"images": [
            {"name": "img1.jpeg", "groups": {"container": 2}},
            {"name": "img2.jpeg", "groups": {"other": 1}},
        ]},
        "yolo11n_coco_proxy": {"images": [
            {"name": "img1.jpeg", "groups": {"proxy_container": 3}},
            {"name": "img2.jpeg", "groups": {"proxy_container": 1}},
        ]},
    }}
    bp = tmp_path / "base.json"
    bp.write_text(json.dumps(base), encoding="utf-8")
    labels = write_labels(tmp_path, [
        {"image_id": "img1", "image_path": "data/real_ehs_curated/img1.jpeg", "width": 100, "height": 100,
         "container_count_gt": "2", "heat_source_count_gt": "1", "active_heat_visible": "true",
         "annotator": "tester", "annotated_at": "2026-12-19T06:00:00Z", "annotation_status": "single_annotated"},
        {"image_id": "img2", "image_path": "data/real_ehs_curated/img2.jpeg", "width": 100, "height": 100,
         "container_count_gt": "1", "heat_source_count_gt": "0", "active_heat_visible": "false",
         "annotator": "tester", "annotated_at": "2026-12-19T06:00:00Z", "annotation_status": "single_annotated"},
    ])
    r = evaluate(labels, bp)
    assert r["status"] == "evaluated" and r["labeled_rows"] == 2
    lm = r["metrics"]["lab_items_yolo_container"]
    # img1: pred2 gt2 -> tp2; img2: pred0 gt1 -> fn1 => precision1.0 recall2/3
    assert (lm["tp"], lm["fp"], lm["fn"]) == (2, 0, 1)
    assert lm["precision"] == 1.0 and lm["recall"] == 0.6667
    # heat: lab pred0 both; gt1/0 => fn1
    assert r["metrics"]["lab_items_yolo_heat"]["tp"] == 0 and r["metrics"]["lab_items_yolo_heat"]["fn"] == 1
    # proxy: img1 pred3 gt2 -> tp2 fp1; img2 pred1 gt1 -> tp1 => tp3 fp1 fn0
    pm = r["metrics"]["coco_proxy_container"]
    assert (pm["tp"], pm["fp"], pm["fn"]) == (3, 1, 0)
    assert "not_evaluated" in r["metrics"]["active_heat_visible"]


def test_unknown_gt_is_skipped_not_counted(tmp_path):
    bp = tmp_path / "base.json"
    bp.write_text(json.dumps({"lanes": {"lab_items_yolo": {"images": [{"name": "img1.jpeg", "groups": {"container": 5}}]}, "yolo11n_coco_proxy": {"images": []}}}), encoding="utf-8")
    labels = write_labels(tmp_path, [{"image_id": "img1", "image_path": "img1.jpeg", "container_count_gt": "unknown",
                                      "annotation_status": "single_annotated"}])
    r = evaluate(labels, bp)
    assert r["status"] == "evaluated"
    assert r["metrics"]["lab_items_yolo_container"]["images_evaluated"] == 0
    assert r["metrics"]["lab_items_yolo_container"]["tp"] == 0


def test_labels_outside_baseline_are_not_counted_as_false_negatives(tmp_path):
    # baseline only ran image1; image2 is labeled gt=5 but has no baseline record -> must be skipped, not FN.
    bp = tmp_path / "base.json"
    bp.write_text(json.dumps({"lanes": {
        "lab_items_yolo": {"images": [{"name": "img1.jpeg", "groups": {"container": 1}}]},
        "yolo11n_coco_proxy": {"images": [{"name": "img1.jpeg", "groups": {"proxy_container": 1}}]},
    }}), encoding="utf-8")
    labels = write_labels(tmp_path, [
        {"image_id": "img1", "image_path": "img1.jpeg", "container_count_gt": "3",
         "annotation_status": "single_user_wechat"},
        {"image_id": "img2", "image_path": "img2.jpeg", "container_count_gt": "5",
         "annotation_status": "single_user_wechat"},
    ])
    r = evaluate(labels, bp)
    lab = r["metrics"]["lab_items_yolo_container"]
    assert lab["images_evaluated"] == 1
    assert (lab["tp"], lab["fp"], lab["fn"]) == (1, 0, 2)  # only img1 (pred1 vs gt3)
    assert lab["images_not_in_baseline"] == ["img2.jpeg"]
    assert r["metrics"]["coco_proxy_container"]["images_not_in_baseline"] == ["img2.jpeg"]
