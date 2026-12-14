"""护目镜头部复核的单元测试（不调用模型、不加载 YOLO）。"""

from unittest.mock import patch

import ppe_zoom


def test_enabled_default_and_switches(monkeypatch):
    monkeypatch.delenv("SAFETY_PPE_ZOOM", raising=False)
    assert ppe_zoom.enabled({}) is False  # 默认关闭，保护低误报主线
    assert ppe_zoom.enabled({"agents": {"perception": {"ppe_zoom": True}}}) is True
    monkeypatch.setenv("SAFETY_PPE_ZOOM", "0")
    assert ppe_zoom.enabled({"agents": {"perception": {"ppe_zoom": True}}}) is False
    monkeypatch.setenv("SAFETY_PPE_ZOOM", "1")
    assert ppe_zoom.enabled({}) is True


def test_scan_returns_unavailable_without_ultralytics(tmp_path, monkeypatch):
    image = tmp_path / "x.jpg"
    image.write_bytes(b"not-an-image")

    def boom(*args, **kwargs):
        raise ImportError("No module named 'ultralytics'")

    monkeypatch.setattr(ppe_zoom, "_person_boxes", boom)
    result = ppe_zoom.scan_image(object(), image)
    assert result["status"] == "unavailable"
    assert result["any_without_goggles"] is False


def test_scan_flags_missing_goggles(tmp_path, monkeypatch):
    from PIL import Image

    image_path = tmp_path / "person.jpg"
    Image.new("RGB", (600, 400), "white").save(image_path)

    monkeypatch.setattr(ppe_zoom, "_person_boxes", lambda image, weights: [(50, 40, 250, 360)])

    class FakeLLM:
        def analyze_images(self, prompt, paths, task=None):
            return {"face_visible": True, "protected": False,
                    "reason": "脸部清晰可见，未佩戴护目镜"}

    result = ppe_zoom.scan_image(FakeLLM(), image_path, work_dir=tmp_path)
    assert result["status"] == "ok"
    assert result["people"] == 1
    assert result["any_without_goggles"] is True


def test_scan_ok_when_face_hidden_even_without_goggles(tmp_path, monkeypatch):
    """看不清脸就不算没戴——这是压误报的关键。"""
    from PIL import Image

    image_path = tmp_path / "person3.jpg"
    Image.new("RGB", (600, 400), "white").save(image_path)
    monkeypatch.setattr(ppe_zoom, "_person_boxes", lambda image, weights: [(50, 40, 250, 360)])

    class FakeLLM:
        def analyze_images(self, prompt, paths, task=None):
            return {"face_visible": False, "protected": False, "reason": "背影，看不到脸"}

    result = ppe_zoom.scan_image(FakeLLM(), image_path, work_dir=tmp_path)
    assert result["any_without_goggles"] is False


def test_scan_ok_when_goggles_present(tmp_path, monkeypatch):
    from PIL import Image

    image_path = tmp_path / "person2.jpg"
    Image.new("RGB", (600, 400), "white").save(image_path)
    monkeypatch.setattr(ppe_zoom, "_person_boxes", lambda image, weights: [(50, 40, 250, 360)])

    class FakeLLM:
        def analyze_images(self, prompt, paths, task=None):
            return {"face_visible": True, "protected": True, "reason": "佩戴了护目镜"}

    result = ppe_zoom.scan_image(FakeLLM(), image_path, work_dir=tmp_path)
    assert result["status"] == "ok"
    assert result["any_without_goggles"] is False


def test_scan_flags_goggles_on_forehead(tmp_path, monkeypatch):
    from PIL import Image

    image_path = tmp_path / "person4.jpg"
    Image.new("RGB", (600, 400), "white").save(image_path)
    monkeypatch.setattr(ppe_zoom, "_person_boxes", lambda image, weights: [(50, 40, 250, 360)])

    class FakeLLM:
        def analyze_images(self, prompt, paths, task=None):
            return {"face_visible": True, "protected": True,
                    "goggles_position": "on_forehead", "reason": "护目镜推到额头"}

    result = ppe_zoom.scan_image(FakeLLM(), image_path, work_dir=tmp_path)
    assert result["any_without_goggles"] is True
    assert result["goggles_positions"] == ["on_forehead"]


