"""护目镜检测否决闸门的测试（不加载真实模型）。"""

import ppe_zoom


def test_has_goggles_returns_none_when_weights_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("SAFETY_PPE_ZOOM_WEIGHTS", str(tmp_path / "nope.pt"))
    image = tmp_path / "x.jpg"
    image.write_bytes(b"x")
    assert ppe_zoom.has_goggles(image) is None


def test_has_goggles_returns_none_on_detector_error(monkeypatch, tmp_path):
    """检测器报错时不能把有风险的样本洗白，必须返回 None 让调用方保持原判。"""
    weights = tmp_path / "broken.pt"
    weights.write_bytes(b"x")
    monkeypatch.setenv("SAFETY_PPE_ZOOM_WEIGHTS", str(weights))
    ppe_zoom.has_goggles.cache.clear()
    monkeypatch.setattr("ppe_zoom.YOLO", None, raising=False)

    image = tmp_path / "y.jpg"
    image.write_bytes(b"x")
    assert ppe_zoom.has_goggles(image) is None
