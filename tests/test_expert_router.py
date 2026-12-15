from types import SimpleNamespace

from lab_yolo import LabYoloDetector


def test_expert_router_filters_assigned_classes(tmp_path, monkeypatch):
    weights = tmp_path / "weights.pt"
    weights.write_bytes(b"fake")
    image = tmp_path / "frame.jpg"
    image.write_bytes(b"fake")
    monkeypatch.setenv("SAFETY_LAB_YOLO_EXPERT_ROUTER", "1")

    class FakeBox:
        cls = [0]
        conf = [0.9]
        xyxy = [[1, 2, 11, 22]]

    class FakeResult:
        names = {0: "beaker", 1: "goggles"}
        boxes = [FakeBox()]

    class FakeModel:
        def predict(self, *args, **kwargs):
            return [FakeResult()]

    detector = LabYoloDetector(weights, review_queue=False)
    monkeypatch.setattr(detector, "_load", lambda: SimpleNamespace(names={0: "beaker", 1: "goggles"}))
    monkeypatch.setattr(detector, "_load_expert", lambda: {"branch": ("yolo", FakeModel(), {"beaker"}, False, 640)})

    detections = detector.detect(image)
    assert len(detections) == 1
    assert detections[0]["label"] == "beaker"
    assert detections[0]["source"] == "expert:branch"
