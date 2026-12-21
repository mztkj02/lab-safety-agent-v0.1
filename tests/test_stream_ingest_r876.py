"""监控流接入模块（src/stream_ingest_r876.py + scripts/stream_probe_r876.py）测试。

原则：**不需要真摄像头、不需要外网**。
* 模板/协议识别/打码是纯函数，直接断言；
* probe / grab_frames 用「本地 HTTP 服务 + 自己生成的视频」当真实流：
  - 一个 5 秒 320x240 的 mp4 由 http.server 提供（HTTP 文件源，等价于本地回放）；
  - 一个纯 Python 的 MJPEG multipart 推送（逐帧 JPEG，等价于摄像头 MJPEG 输出）；
  - 有 ffmpeg 时再生成一份 HLS（m3u8 + ts），覆盖分段拉流；
  - 一个必然不通的端口，覆盖「连接超时」的中文报错路径。
* RTSP / RTMP 需要额外起流媒体服务（mediamtx），不适合塞进单元测试，
  实机验证结果写在 reports/fusion/qa/STREAM_INGEST_r876.md 里。
"""

import functools
import http.server
import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
for _path in (SRC, SCRIPTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import stream_ingest_r876 as si  # noqa: E402
import stream_probe_r876 as cli  # noqa: E402

try:  # opencv 是 requirements 里的核心依赖；缺了只跳过需要解码的用例
    import cv2
    import numpy as np
except Exception:  # noqa: BLE001
    cv2 = None
    np = None

requires_cv2 = pytest.mark.skipif(cv2 is None, reason="需要 opencv-python")


@pytest.fixture(autouse=True)
def _allow_loopback_stream_tests(monkeypatch):
    """r896 安全默认：流测试的本地 127.0.0.1 假流显式加入白名单（生产默认不允许）。"""
    monkeypatch.setenv("SAFETY_STREAM_ALLOWED_HOSTS", "127.0.0.1,localhost,::1")


# --------------------------------------------------------------------------- 本地假流


def _make_mp4(path: Path, seconds: float = 5.0, fps: int = 10, width: int = 320, height: int = 240) -> None:
    """生成一段画面会动的 mp4；每帧颜色/位置不同，便于肉眼确认抽帧没重复。"""
    assert cv2 is not None
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), float(fps), (width, height))
    if not writer.isOpened():
        pytest.skip("当前环境没有可用的 mp4v 编码器，无法生成本地测试视频")
    try:
        for index in range(int(seconds * fps)):
            frame = np.full((height, width, 3), (30, 30, 30 + index % 200), np.uint8)
            cv2.circle(frame, (20 + (index * 5) % (width - 40), height // 2), 18, (0, 0, 255), -1)
            writer.write(frame)
    finally:
        writer.release()


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args, **kwargs):  # noqa: D102 - 测试里不要刷屏
        pass


@pytest.fixture(scope="module")
def media(tmp_path_factory):
    """一个本地 HTTP 服务，托管测试视频（mp4，必要时再放 HLS 目录）。"""
    root = tmp_path_factory.mktemp("r876_media")
    mp4 = root / "sample.mp4"
    _make_mp4(mp4)
    handler = functools.partial(_QuietHandler, directory=str(root))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    try:
        yield {"root": root, "mp4": mp4, "base": f"http://127.0.0.1:{port}"}
    finally:
        server.shutdown()
        server.server_close()


class _MjpegHandler(http.server.BaseHTTPRequestHandler):
    """MJPEG multipart 推送：和常见 IPC 的 /video.mjpg 一样的 Content-Type。"""

    def log_message(self, *args, **kwargs):
        pass

    def do_GET(self):  # noqa: N802 - BaseHTTPRequestHandler 约定
        if not self.path.startswith("/video.mjpg"):
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace;boundary=frame")
        self.end_headers()
        index = 0
        try:
            while not getattr(self.server, "stopping", False):
                frame = np.full((240, 320, 3), (40, 40, 40), np.uint8)
                cv2.circle(frame, (40 + (index * 7) % 240, 120), 18, (0, 220, 0), -1)
                ok, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
                if not ok:
                    break
                payload = buffer.tobytes()
                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                 + str(len(payload)).encode() + b"\r\n\r\n")
                self.wfile.write(payload)
                self.wfile.write(b"\r\n")
                self.wfile.flush()
                index += 1
                time.sleep(0.05)
        except (BrokenPipeError, ConnectionResetError):
            return


@pytest.fixture()
def mjpeg_url():
    assert cv2 is not None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MjpegHandler)
    server.stopping = False
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/video.mjpg"
    finally:
        server.stopping = True
        server.shutdown()
        server.server_close()


class _NotFoundHandler(http.server.BaseHTTPRequestHandler):
    """固定返回 404，用来复现 ffprobe stderr 回显带 ?token= 的 URL。"""

    def log_message(self, *args, **kwargs):
        pass

    def do_GET(self):  # noqa: N802 - BaseHTTPRequestHandler 约定
        self.send_error(404)


@pytest.fixture()
def not_found_url():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _NotFoundHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/live?token=QuerySecret77"
    finally:
        server.shutdown()
        server.server_close()


def _hls_url(media) -> str:
    """用 ffmpeg 把 mp4 转成 HLS 放到 HTTP 服务的 hls/ 子目录。"""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("没有 ffmpeg，跳过 HLS 实测")
    out = Path(media["root"]) / "hls"
    out.mkdir(exist_ok=True)
    common = [
        ffmpeg, "-y", "-loglevel", "error", "-i", str(media["mp4"]),
        "-g", "10", "-f", "hls", "-hls_time", "1", "-hls_list_size", "0",
        "-hls_segment_filename", str(out / "seg%03d.ts"), str(out / "index.m3u8"),
    ]
    last_error = ""
    for encoder in ("libx264", "mpeg4"):
        try:
            completed = subprocess.run(common[:1] + ["-c:v", encoder] + common[1:],
                                       capture_output=True, timeout=120, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            last_error = str(exc)
            continue
        if completed.returncode == 0 and (out / "index.m3u8").is_file():
            return f"{media['base']}/hls/index.m3u8"
        last_error = (completed.stderr or b"").decode("utf-8", "replace")[-400:]
    pytest.skip(f"ffmpeg 生成 HLS 失败：{last_error}")


# --------------------------------------------------------------------------- 模板与品牌


def test_vendor_aliases_accept_chinese_and_short_names():
    for alias in ("hikvision", "HIK", "海康", "海康威视"):
        assert si.normalize_vendor(alias) == "hikvision"
    assert si.normalize_vendor("大华") == "dahua"
    assert si.normalize_vendor("宇视") == "uniview"
    assert si.normalize_vendor("天地伟业") == "tiandy"
    assert si.normalize_vendor("tp-link") == "tplink"
    assert si.normalize_vendor("通用") == "generic"
    with pytest.raises(ValueError):
        si.normalize_vendor("某不存在的牌子")
    with pytest.raises(ValueError):
        si.normalize_vendor("")


def test_build_url_hikvision_main_sub_and_channels():
    main = si.build_url("hikvision", "192.168.1.64", "admin", "pw")
    assert main == "rtsp://admin:pw@192.168.1.64:554/Streaming/Channels/101"
    sub = si.build_url("hikvision", "192.168.1.64", "admin", "pw", stream="sub")
    assert sub == "rtsp://admin:pw@192.168.1.64:554/Streaming/Channels/102"
    channel5 = si.build_url("hikvision", "cam.local", "u", "p", channel=5)
    assert channel5.endswith("/Streaming/Channels/501")
    assert si.build_url("海康", "cam.local", "u", "p", channel=5, stream="主") == channel5


def test_build_url_dahua_subtype_mapping():
    main = si.build_url("dahua", "10.0.0.2", "admin", "pw", channel=3)
    assert main == "rtsp://admin:pw@10.0.0.2:554/cam/realmonitor?channel=3&subtype=0"
    sub = si.build_url("dahua", "10.0.0.2", "admin", "pw", channel=3, stream="sub")
    assert sub == "rtsp://admin:pw@10.0.0.2:554/cam/realmonitor?channel=3&subtype=1"


def test_build_url_uniview_main_and_sub_fails_closed():
    assert si.build_url("uniview", "10.0.0.3", "admin", "pw") == "rtsp://admin:pw@10.0.0.3:554/media/video1"
    # 宇视子码流路径随固件不同，模板故意不给，必须报错而不是编一个连不上的地址
    with pytest.raises(si.UnsupportedTemplateError):
        si.build_url("uniview", "10.0.0.3", "admin", "pw", stream="sub")
    explicit = si.build_url("uniview", "10.0.0.3", "admin", "pw", stream="sub", path="/media/video2")
    assert explicit.endswith("/media/video2")


def test_build_url_tiandy_and_tplink_stream_paths():
    for vendor in ("tiandy", "tplink"):
        assert si.build_url(vendor, "10.0.0.4", "admin", "pw").endswith("/stream1")
        assert si.build_url(vendor, "10.0.0.4", "admin", "pw", stream="sub").endswith("/stream2")


def test_build_url_generic_base_and_explicit_path():
    assert si.build_url("generic", "10.0.0.5", "admin", "pw") == "rtsp://admin:pw@10.0.0.5:554/"
    custom = si.build_url("generic", "10.0.0.5", "admin", "pw", path="live/ch0")
    assert custom == "rtsp://admin:pw@10.0.0.5:554/live/ch0"


def test_build_url_host_port_override():
    assert si.build_url("hikvision", "10.0.0.6", "u", "p", port=8554).endswith(":8554/Streaming/Channels/101")
    assert si.build_url("hikvision", "10.0.0.6:8554", "u", "p").startswith("rtsp://u:p@10.0.0.6:8554/")
    with pytest.raises(ValueError):  # host 自带端口又给 port，冲突
        si.build_url("hikvision", "10.0.0.6:8554", "u", "p", port=554)
    with pytest.raises(ValueError):
        si.build_url("hikvision", "http://10.0.0.6", "u", "p")
    with pytest.raises(ValueError):
        si.build_url("hikvision", "10.0.0.6", "u", "p", port=70000)


def test_build_url_percent_encodes_credentials():
    """密码里的 @ : / 必须编码，否则 URL 会被解析错（这是实际踩过的坑）。"""
    url = si.build_url("hikvision", "10.0.0.7", "ad@min", "p@ss:w/rd")
    assert "ad%40min" in url and "p%40ss%3Aw%2Frd" in url
    assert url.count("@") == 1  # 只有 userinfo 分隔符那个 @
    parsed = si.describe_stream(url)
    assert parsed.username == "ad@min"
    assert parsed.password == "p@ss:w/rd"


def test_build_url_without_credentials_and_validation():
    assert si.build_url("tplink", "10.0.0.8") == "rtsp://10.0.0.8:554/stream1"
    with pytest.raises(ValueError):  # 只有密码没有用户名
        si.build_url("tplink", "10.0.0.8", "", "pw")
    with pytest.raises(ValueError):
        si.build_url("tplink", "10.0.0.8", "u", "p", channel=0)
    with pytest.raises(ValueError):
        si.build_url("tplink", "10.0.0.8", "u", "p", stream="third")


# --------------------------------------------------------------------------- 打码


def test_mask_url_masks_password_and_secret_query_params():
    masked = si.mask_url("rtsp://admin:S3cret!@192.168.1.10:554/Streaming/Channels/101")
    assert masked == "rtsp://admin:***@192.168.1.10:554/Streaming/Channels/101"
    query = si.mask_url("rtsp://admin:pw@cam:554/live?channel=1&password=abc&token=t0k")
    assert "pw" not in query and "abc" not in query and "t0k" not in query
    assert "channel=1" in query and query.count("***") >= 3
    assert si.mask_url("http://cam/video.mjpg") == "http://cam/video.mjpg"
    assert si.mask_url("rtsp://cam:554/live") == "rtsp://cam:554/live"
    # r896：无密码的 userinfo 也可能是 token（rtsp://TOKEN@host）→ 整段打码，fail closed
    assert si.mask_url("rtsp://user@cam:554/live") == "rtsp://***@cam:554/live"
    assert si.mask_url("") == ""
    # 不是 URL 的字符串原样返回（没有 host 位置，也就没有密码可打码）
    assert si.mask_url("./local/video.mp4") == "./local/video.mp4"


def test_stream_source_never_leaks_password():
    raw = si.build_url("dahua", "10.0.0.9", "admin", "Sup3rSecret", channel=2)
    source = si.describe_stream(raw)
    assert "Sup3rSecret" not in repr(source)
    assert "Sup3rSecret" not in str(source)
    payload = json.dumps(source.to_dict(), ensure_ascii=False)
    assert "Sup3rSecret" not in payload
    assert "***" in payload
    assert source.to_dict()["has_password"] is True
    assert source.password == "Sup3rSecret"  # 连接时内部还要用


# --------------------------------------------------------------------------- 打码补全（AUDIT_SECURITY_r883 §2.1）


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("rtsp:admin:TopSecretX@cam:554/live", "rtsp:admin:***@cam:554/live"),
        ("rtsp:/admin:TopSecretX@cam:554/live", "rtsp:/admin:***@cam:554/live"),
        ("admin:TopSecretX@cam:554/live", "admin:***@cam:554/live"),
        ("rtsp://admin:TopSecretX@[::1/live", "rtsp://admin:***@[::1/live"),
        ("rtsp://admin:TopSecretX@cam:notaport/live", "rtsp://admin:***@cam:notaport/live"),
        ("rtsp://admin:Top/Secret@host/live", "rtsp://admin:***@host/live"),
        (
            "rtsp:admin:TopSecretX@cam:554/live?token=QuerySecret77&channel=1",
            "rtsp:admin:***@cam:554/live?token=***&channel=1",
        ),
    ],
)
def test_redact_url_masks_malformed_urls(raw, expected):
    """少写 //、非法 IPv6/端口、密码里带 / 的畸形串都不能原样回显密码。"""
    masked = si.redact_url(raw)
    assert masked == expected
    assert "***" in masked
    for secret in ("TopSecretX", "QuerySecret77", "Top/Secret"):
        assert secret not in masked


def test_redact_url_masks_query_secrets_in_url_and_relative_path():
    url = (
        "rtsp://admin:TopSecret9@10.0.0.5:554/Streaming/Channels/101"
        "?token=QuerySecret77&channel=1&api_key=KeySecret88&password=PassSecret99"
    )
    masked = si.redact_url(url)
    for secret in ("TopSecret9", "QuerySecret77", "KeySecret88", "PassSecret99"):
        assert secret not in masked
    assert "channel=1" in masked
    assert masked.count("***") == 4  # userinfo + token + api_key + password
    assert masked.startswith("rtsp://admin:***@10.0.0.5:554/Streaming/Channels/101?")
    # 相对路径（如 to_dict()["path"]）没有 netloc，也要打码 query；普通路径原样。
    assert si.redact_url("/live?token=QuerySecret77&channel=1") == "/live?token=***&channel=1"
    assert si.redact_url("http://cam/video.mjpg") == "http://cam/video.mjpg"
    assert si.redact_url("") == ""


def test_sanitize_error_redacts_embedded_urls_and_key_value_secrets():
    text = (
        "ffprobe 也失败：http://127.0.0.1:61879/live?token=QuerySecret77&api_key=KeySecret88: "
        "Server returned 404 Not Found; got rtsp:admin:TopSecretX@cam:554/live; "
        "password=PassSecret99; proxy=ok"
    )
    cleaned = si._sanitize_error(text)
    for secret in ("QuerySecret77", "KeySecret88", "TopSecretX", "PassSecret99"):
        assert secret not in cleaned
    assert "Server returned 404 Not Found" in cleaned
    assert "127.0.0.1:61879" in cleaned
    assert "proxy=ok" in cleaned
    assert "rtsp:admin:***@cam:554/live" in cleaned
    assert si._sanitize_error(None) == ""
    assert si._sanitize_error("") == ""


def test_describe_stream_malformed_urls_raise_redacted_value_error():
    bad_urls = [
        "rtsp:admin:TopSecretX@cam:554/live",
        "rtsp:/admin:TopSecretX@cam:554/live",
        "admin:TopSecretX@cam:554/live",
        "rtsp://admin:TopSecretX@[::1/live",
        "rtsp://admin:TopSecretX@cam:notaport/live",
        "rtsp://admin:TopSecretX@cam:99999/live",
        "rtsp:admin:TopSecretX@cam:554/live?token=QuerySecret77",
    ]
    for raw in bad_urls:
        with pytest.raises(ValueError) as excinfo:
            si.describe_stream(raw)
        message = str(excinfo.value)
        assert "TopSecretX" not in message
        assert "QuerySecret77" not in message
        assert "***" in message
        # 底层异常（可能带明文）不能挂到 __cause__ / 被 traceback 打出来。
        assert excinfo.value.__cause__ is None
        assert excinfo.value.__suppress_context__ is True


def test_describe_to_dict_path_and_url_mask_query_token():
    url = (
        "rtsp://admin:TopSecret9@10.0.0.5:554/Streaming/Channels/101"
        "?token=QuerySecret77&channel=1"
    )
    source = si.describe_stream(url)
    data = source.to_dict()
    payload = json.dumps(data, ensure_ascii=False)
    for secret in ("TopSecret9", "QuerySecret77"):
        assert secret not in payload
        assert secret not in repr(source)
        assert secret not in str(source)
    assert data["url"] == (
        "rtsp://admin:***@10.0.0.5:554/Streaming/Channels/101?token=***&channel=1"
    )
    assert data["path"] == "/Streaming/Channels/101?token=***&channel=1"
    assert data["has_password"] is True
    # 内部连接仍然用未打码的原始 URL。
    assert source.url == url


def test_malformed_url_errors_redacted_in_grab_and_pull():
    raw = "rtsp:admin:TopSecretX@cam:554/live?token=QuerySecret77"
    with pytest.raises(ValueError) as excinfo:
        si.grab_frames(raw, n=1, timeout=0.5)
    message = str(excinfo.value)
    assert "TopSecretX" not in message and "QuerySecret77" not in message
    assert "***" in message
    # r896 VID-19：pull_once 不再抛异常，改为结构化失败（仍不得回显凭据）。
    pulled = si.pull_once(raw, timeout=0.5)
    assert pulled["ok"] is False and pulled["error_code"] == "invalid_argument"
    assert "TopSecretX" not in pulled["error"] and "QuerySecret77" not in pulled["error"]
    assert "***" in pulled["error"]


# --------------------------------------------------------------------------- 协议识别


@pytest.mark.parametrize(
    ("url", "protocol", "live"),
    [
        ("rtsp://admin:pw@192.168.1.10:554/Streaming/Channels/101", "rtsp", True),
        ("rtsp://192.168.1.10:554/Streaming/Channels/101?tcp", "rtsp", True),
        ("rtmp://192.168.1.10/live/stream", "rtmp", True),
        ("http://192.168.1.10:8080/live/index.m3u8", "hls", True),
        ("https://example.com/video/stream.m3u8?sign=abc", "hls", True),
        ("http://192.168.1.10:8080/live/stream.flv", "http-flv", True),
        ("http://192.168.1.10:8080/video.mjpg", "mjpeg", True),
        ("http://192.168.1.10/mjpg/video.mjpg", "mjpeg", True),
        ("http://192.168.1.10/videostream.cgi?action=stream", "mjpeg", True),
        ("http://example.com/demo.mp4", "http-file", False),
        ("http://example.com/live", "http", True),
        ("rtsp://cam.local:554/onvif/media_service", "onvif", True),
    ],
)
def test_describe_stream_protocols(url, protocol, live):
    source = si.describe_stream(url)
    assert source.protocol == protocol
    assert source.is_live is live
    assert source.to_dict()["protocol"] == protocol


def test_describe_stream_guesses_vendor_from_path():
    assert si.describe_stream("rtsp://h/Streaming/Channels/101").vendor == "hikvision"
    assert si.describe_stream("rtsp://h/cam/realmonitor?channel=1&subtype=0").vendor == "dahua"
    assert si.describe_stream("rtsp://h/media/video1").vendor == "uniview"
    assert si.describe_stream("rtsp://h/stream1").vendor == "tplink"
    assert si.describe_stream("rtsp://h/whatever").vendor == ""


def test_describe_stream_onvif_is_explained_not_faked():
    source = si.describe_stream("rtsp://cam.local:554/onvif/device_service")
    assert source.protocol == "onvif"
    assert any("RTSP" in note for note in source.notes), "ONVIF 只是控制面，必须说明媒体仍走 RTSP"
    # onvif:// 本身不是媒体地址：识别成 onvif 并在 notes 里说明，但不假装能取流
    fake = si.describe_stream("onvif://cam.local/device_service")
    assert fake.protocol == "onvif"
    assert any("WS-Discovery" in note for note in fake.notes)


def test_describe_stream_local_file(tmp_path):
    video = tmp_path / "sample.mp4"
    video.write_bytes(b"not really a video")
    source = si.describe_stream(str(video), allow_local=True)
    assert source.protocol == "file" and source.is_live is False
    # 仅凭后缀也认（文件可能还没落盘）
    assert si.describe_stream(str(tmp_path / "future.mkv"), allow_local=True).protocol == "file"


def test_describe_stream_rejects_bad_inputs():
    with pytest.raises(ValueError):
        si.describe_stream("")
    with pytest.raises(ValueError):
        si.describe_stream("192.168.1.64")
    with pytest.raises(ValueError):
        si.describe_stream("ftp://192.168.1.64/video")
    with pytest.raises(ValueError):
        si.describe_stream("rtsp://192.168.1.64:99999/live")
    with pytest.raises(TypeError):
        si.describe_stream(None)


# --------------------------------------------------------------------------- probe / grab


@requires_cv2
def test_probe_http_video_reports_metadata_and_masked_url(media):
    url = f"{media['base']}/sample.mp4"
    result = si.probe(url, timeout=5)
    assert result["reachable"] is True
    assert result["frame_read"] is True
    assert result["backend"] == "cv2"
    assert (result["width"], result["height"]) == (320, 240)
    assert result["fps"] == pytest.approx(10.0, abs=0.5)
    assert result["error"] == ""
    assert result["elapsed_ms"] > 0
    assert result["protocol"] == "http-file"


@requires_cv2
def test_probe_masks_password_in_result():
    # 不可达地址 + 带密码：结果里只允许出现 ***
    result = si.probe("rtsp://admin:TopSecret@127.0.0.1:18554/live", timeout=1.5)
    assert result["reachable"] is False
    assert "TopSecret" not in json.dumps(result, ensure_ascii=False)
    assert "admin:***@" in result["url"]
    assert result["error"], "失败必须给出中文原因"


@requires_cv2
def test_probe_unreachable_port_reports_timeout_not_hang():
    started = time.perf_counter()
    result = si.probe("http://127.0.0.1:1/nope.mp4", timeout=1.5)
    elapsed = time.perf_counter() - started
    assert result["reachable"] is False
    assert "超时" in result["error"] or "拒绝" in result["error"]
    assert elapsed < 6.0, f"探测不该挂住，实际 {elapsed:.1f}s"


@requires_cv2
def test_probe_local_file_path(media):
    result = si.probe(str(media["mp4"]), timeout=5, allow_local=True)
    assert result["reachable"] is True
    assert result["protocol"] == "file"
    assert (result["width"], result["height"]) == (320, 240)


@requires_cv2
def test_grab_frames_samples_one_fps_with_timestamps(media, tmp_path):
    url = f"{media['base']}/sample.mp4"
    started = time.perf_counter()
    frames = si.grab_frames(url, n=3, fps=1.0, out_dir=tmp_path / "out")
    elapsed = time.perf_counter() - started
    assert len(frames) == 3
    assert [round(frame["target_seconds"], 3) for frame in frames] == [0.0, 1.0, 2.0]
    stamps = [frame["timestamp"] for frame in frames]
    assert stamps == sorted(stamps)
    assert stamps[-1] - stamps[0] >= 2.0, "1 FPS 采样三帧应跨约 2 秒"
    for frame in frames:
        path = Path(frame["path"])
        assert path.is_file() and path.suffix == ".jpg"
        assert path.read_bytes()[:2] == b"\xff\xd8", "必须是真的 JPEG"
        assert frame["size_bytes"] > 500
        assert (frame["width"], frame["height"]) == (320, 240)
    assert elapsed < 10.0, "HTTP 文件源有自己的时间戳，不该按墙钟等 2 秒"


@requires_cv2
def test_grab_frames_rejects_sampling_below_one_fps(media):
    with pytest.raises(ValueError, match="1.0"):
        si.grab_frames(f"{media['base']}/sample.mp4", n=2, fps=0.5)
    with pytest.raises(ValueError):
        si.grab_frames(f"{media['base']}/sample.mp4", n=0)
    with pytest.raises(ValueError):
        si.grab_frames(f"{media['base']}/sample.mp4", n=2, fps=120)


@requires_cv2
def test_grab_frames_unreachable_raises_chinese_error():
    with pytest.raises(si.StreamNotReachableError) as excinfo:
        si.grab_frames("http://127.0.0.1:1/nope.mp4", n=1, timeout=1.5, out_dir=None)
    assert "127.0.0.1:1" in str(excinfo.value)
    assert any(word in str(excinfo.value) for word in ("超时", "拒绝", "无法打开"))


@requires_cv2
def test_pull_once_writes_frame_and_can_skip_saving(media, tmp_path):
    url = f"{media['base']}/sample.mp4"
    saved = si.pull_once(url, timeout=5, out_dir=tmp_path / "pull")
    assert saved["ok"] is True
    assert saved["saved"] is True and Path(saved["path"]).is_file()
    assert (saved["width"], saved["height"]) == (320, 240)

    skipped = si.pull_once(url, timeout=5, out_dir=tmp_path / "pull2", save=False)
    assert skipped["ok"] is True
    assert skipped["saved"] is False and skipped["path"] is None
    assert not (tmp_path / "pull2").exists() or not list((tmp_path / "pull2").iterdir())


@requires_cv2
def test_pull_once_unreachable_returns_error_not_raise():
    result = si.pull_once("rtsp://admin:pw@127.0.0.1:18554/live", timeout=1.5)
    assert result["ok"] is False
    assert result["error"] and "pw" not in result["url"]


def test_probe_sanitizes_cv2_open_error_with_secret(monkeypatch):
    """cv2 的 open 错误（曾被 result['error'] 原样带出）也要先打码。"""
    raw = "rtsp://admin:TopSecretX@127.0.0.1:18554/live?token=QuerySecret77"

    def fake_open(url, *args, **kwargs):
        return None, f"cv2.error: could not open {url}"

    monkeypatch.setattr(si, "_open_capture", fake_open)
    result = si.probe(raw, timeout=1.0, allow_ffprobe=False)
    dumped = json.dumps(result, ensure_ascii=False)
    assert result["reachable"] is False
    for secret in ("TopSecretX", "QuerySecret77"):
        assert secret not in dumped
    assert "***" in result["error"]
    assert "cv2.error" in result["error"]


def test_probe_sanitizes_exception_from_cv2_layer(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("bad URL rtsp://admin:TopSecretX@host:554/live?token=QuerySecret77")

    monkeypatch.setattr(si, "_open_capture", boom)
    result = si.probe("http://127.0.0.1:9/live?token=QuerySecret77", timeout=1.0, allow_ffprobe=False)
    dumped = json.dumps(result, ensure_ascii=False)
    for secret in ("TopSecretX", "QuerySecret77"):
        assert secret not in dumped
    assert "探测失败" in result["error"]
    assert "***" in result["error"]


def test_probe_notes_sanitize_injected_ffprobe_error(monkeypatch):
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: (None, "cv2 无法打开该流"))
    raw_error = (
        "http://127.0.0.1:9/live?token=QuerySecret77&api_key=KeySecret88: "
        "Server returned 404 Not Found"
    )
    monkeypatch.setattr(
        si, "_ffprobe_media", lambda url, timeout: {"ok": False, "error": raw_error}
    )
    result = si.probe("http://127.0.0.1:9/live?token=QuerySecret77&api_key=KeySecret88", timeout=1.0)
    dumped = json.dumps(result, ensure_ascii=False)
    for secret in ("QuerySecret77", "KeySecret88"):
        assert secret not in dumped
    ffprobe_notes = [n for n in result["notes"] if "ffprobe" in n]
    assert ffprobe_notes and any("token=***" in n for n in ffprobe_notes)
    assert "404" in result["error"]


def test_probe_ffprobe_404_notes_are_redacted(not_found_url, monkeypatch):
    """真跑 ffprobe：404 的 stderr 会回显整条 URL，notes/JSON 里不能带 ?token= 明文。"""
    if si._ffprobe_bin() is None:
        pytest.skip("需要 ffprobe")
    # 跳过 cv2 的等待，确保真的走到 ffprobe 兜底分支。
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: (None, "cv2 无法打开该流"))
    result = si.probe(not_found_url, timeout=3)
    dumped = json.dumps(result, ensure_ascii=False)
    assert result["reachable"] is False
    assert "QuerySecret77" not in dumped
    ffprobe_notes = [n for n in result["notes"] if "ffprobe" in n]
    assert ffprobe_notes, result["notes"]
    assert all("QuerySecret77" not in n for n in ffprobe_notes)
    assert any("token=***" in n for n in ffprobe_notes), ffprobe_notes
    assert "404" in result["error"]


@requires_cv2
def test_grab_frames_error_masks_open_error_secrets(monkeypatch):
    raw = "rtsp://admin:TopSecretX@127.0.0.1:18554/live?token=QuerySecret77"
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: (None, f"cv2 error {a[0]}"))
    with pytest.raises(si.StreamNotReachableError) as excinfo:
        si.grab_frames(raw, n=1, timeout=1.0)
    message = str(excinfo.value)
    for secret in ("TopSecretX", "QuerySecret77"):
        assert secret not in message
    assert "***" in message


@requires_cv2
def test_pull_once_error_masks_password_and_token(monkeypatch):
    raw = "rtsp://admin:TopSecretX@127.0.0.1:18554/live?token=QuerySecret77"
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: (None, f"cv2 failed {a[0]}"))
    result = si.pull_once(raw, timeout=1.0)
    dumped = json.dumps(result, ensure_ascii=False)
    assert result["ok"] is False and result["error"]
    for secret in ("TopSecretX", "QuerySecret77"):
        assert secret not in dumped
    assert "***" in result["error"]


@requires_cv2
def test_probe_and_grab_mjpeg_stream(mjpeg_url, tmp_path):
    result = si.probe(mjpeg_url, timeout=5)
    assert result["reachable"] is True
    assert result["protocol"] == "mjpeg"
    assert (result["width"], result["height"]) == (320, 240)

    frames = si.grab_frames(mjpeg_url, n=1, fps=1.0, out_dir=tmp_path / "mjpeg")
    assert len(frames) == 1
    assert Path(frames[0]["path"]).read_bytes()[:2] == b"\xff\xd8"


@requires_cv2
def test_probe_and_grab_hls(media, tmp_path):
    url = _hls_url(media)
    result = si.probe(url, timeout=8)
    assert result["protocol"] == "hls"
    assert result["reachable"] is True
    assert (result["width"], result["height"]) == (320, 240)

    frames = si.grab_frames(url, n=2, fps=1.0, max_seconds=8, out_dir=tmp_path / "hls")
    assert len(frames) == 2
    assert frames[1]["timestamp"] - frames[0]["timestamp"] >= 0.8


# --------------------------------------------------------------------------- CLI


def test_cli_list_shows_protocols_and_vendors(capsys):
    assert cli.main(["list"]) == cli.EXIT_OK
    out = capsys.readouterr().out
    for protocol in ("rtsp", "hls", "http-flv", "mjpeg", "onvif", "rtmp"):
        assert protocol in out
    for vendor in ("hikvision", "dahua", "uniview", "tiandy", "tplink"):
        assert vendor in out


def test_cli_describe_json_masks_password(capsys):
    code = cli.main(["describe", "rtsp://admin:P@ssw0rd@10.0.0.9:554/cam/realmonitor?channel=1&subtype=0", "--json"])
    assert code == cli.EXIT_OK
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert payload["protocol"] == "rtsp"
    assert payload["vendor"] == "dahua"
    assert "P@ssw0rd" not in out and "***" in out
    assert payload["host"] == "10.0.0.9" and payload["port"] == 554


def test_cli_build_masks_password_and_can_write_url_file(tmp_path, capsys):
    target = tmp_path / "cam_url.txt"
    code = cli.main([
        "build", "-v", "hikvision", "-H", "10.0.0.10", "-u", "admin",
        "--password", "S3cr3t!", "--channel", "2", "--out-url", str(target),
    ])
    assert code == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "S3cr3t" not in out, "终端绝不能回显密码"
    assert "S3cr3t" not in out and "***" in out
    raw = target.read_text(encoding="utf-8").strip()
    assert raw == "rtsp://admin:S3cr3t%21@10.0.0.10:554/Streaming/Channels/201"
    assert "admin" in out and "201" in out


def test_cli_build_reads_password_from_env(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("R876_CAM_PASS", "EnvSecret")
    code = cli.main(["build", "-v", "dahua", "-H", "10.0.0.11", "-u", "admin",
                     "--password-env", "R876_CAM_PASS", "--out-url", str(tmp_path / "u.txt")])
    assert code == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "EnvSecret" not in out
    assert (tmp_path / "u.txt").read_text(encoding="utf-8").strip() == (
        "rtsp://admin:EnvSecret@10.0.0.11:554/cam/realmonitor?channel=1&subtype=0"
    )


@requires_cv2
def test_cli_probe_json_and_exit_code(media, capsys):
    url = f"{media['base']}/sample.mp4"
    assert cli.main(["probe", url, "--timeout", "5", "--json"]) == cli.EXIT_OK
    payload = json.loads(capsys.readouterr().out)
    assert payload["reachable"] is True and payload["width"] == 320

    assert cli.main(["probe", "http://127.0.0.1:1/x.mp4", "--timeout", "1", "--json"]) == cli.EXIT_UNREACHABLE
    failed = json.loads(capsys.readouterr().out)
    assert failed["reachable"] is False and failed["error"]


@requires_cv2
def test_cli_grab_writes_frames(media, tmp_path, capsys):
    url = f"{media['base']}/sample.mp4"
    code = cli.main(["grab", url, "--n", "2", "--fps", "1", "--out-dir", str(tmp_path / "cli_grab"), "--json"])
    assert code == cli.EXIT_OK
    payload = json.loads(capsys.readouterr().out)
    assert payload["count"] == 2
    assert all(Path(frame["path"]).is_file() for frame in payload["frames"])


def test_cli_exit_codes_for_bad_input(tmp_path, capsys):
    assert cli.main(["describe", ""]) == cli.EXIT_BAD_ARGS
    assert cli.main(["describe", "not-a-stream"]) == cli.EXIT_BAD_ARGS
    assert cli.main(["probe", "ftp://host/x"]) == cli.EXIT_BAD_ARGS
    assert cli.main(["build", "-v", "nope", "-H", "10.0.0.1"]) == cli.EXIT_BAD_ARGS
    assert cli.main(["build", "-v", "uniview", "-H", "10.0.0.1", "-u", "u", "--password", "p", "--stream", "sub"]) == cli.EXIT_BAD_ARGS
    text = capsys.readouterr().out
    assert "[错误]" in text


def test_cli_pull_no_save(media, capsys):
    if cv2 is None:
        pytest.skip("需要 opencv-python")
    url = f"{media['base']}/sample.mp4"
    assert cli.main(["pull", url, "--timeout", "5", "--no-save", "--json"]) == cli.EXIT_OK
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True and payload["saved"] is False


def test_cli_describe_malformed_and_token_urls_are_redacted(capsys):
    bad = "rtsp:admin:TopSecretX@cam:554/live?token=QuerySecret77"
    for args in (["describe", bad], ["describe", bad, "--json"]):
        assert cli.main(args) == cli.EXIT_BAD_ARGS
        out = capsys.readouterr().out
        assert "TopSecretX" not in out and "QuerySecret77" not in out
        assert "***" in out

    good = (
        "rtsp://admin:TopSecret9@10.0.0.5:554/Streaming/Channels/101"
        "?token=QuerySecret77&channel=1"
    )
    assert cli.main(["describe", good]) == cli.EXIT_OK
    text = capsys.readouterr().out
    assert "TopSecret9" not in text and "QuerySecret77" not in text
    assert "token=***&channel=1" in text

    assert cli.main(["describe", good, "--json"]) == cli.EXIT_OK
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert "TopSecret9" not in out and "QuerySecret77" not in out
    assert payload["path"] == "/Streaming/Channels/101?token=***&channel=1"
    assert payload["url"].endswith("/Streaming/Channels/101?token=***&channel=1")


def test_cli_bad_url_paths_and_build_host_are_redacted(capsys):
    bad = "rtsp:admin:TopSecretX@cam:554/live?token=QuerySecret77"
    for argv in (["probe", bad], ["grab", bad], ["pull", bad]):
        assert cli.main(argv) == cli.EXIT_BAD_ARGS
        out = capsys.readouterr().out
        assert "TopSecretX" not in out and "QuerySecret77" not in out
        assert "***" in out
    assert cli.main([
        "build", "-v", "hikvision", "-H", "rtsp:admin:TopSecretX@host",
        "-u", "admin", "--password", "PassSecret99",
    ]) == cli.EXIT_BAD_ARGS
    out = capsys.readouterr().out
    assert "TopSecretX" not in out and "PassSecret99" not in out
    assert "***" in out


def test_cli_probe_text_and_json_redact_error_and_notes(monkeypatch, capsys):
    raw = "http://127.0.0.1:9/live?token=QuerySecret77&api_key=KeySecret88"
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: (None, "cv2 无法打开该流"))

    def fake_ffprobe(url, timeout):
        return {"ok": False, "error": f"{url}: Server returned 404 Not Found"}

    monkeypatch.setattr(si, "_ffprobe_media", fake_ffprobe)
    for extra in ([], ["--json"]):
        assert cli.main(["probe", raw, "--timeout", "1", *extra]) == cli.EXIT_UNREACHABLE
        out = capsys.readouterr().out
        assert "QuerySecret77" not in out and "KeySecret88" not in out
        assert "***" in out
        if extra:
            payload = json.loads(out)
            assert payload["reachable"] is False
            assert any("token=***" in note for note in payload["notes"]), payload["notes"]
        else:
            assert "ffprobe" in out and "404" in out


@requires_cv2
def test_cli_grab_and_pull_error_output_redacted(monkeypatch, capsys):
    raw = "rtsp://admin:TopSecretX@127.0.0.1:18554/live?token=QuerySecret77"
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: (None, f"cv2 failed {a[0]}"))
    for argv, expected_code in (
        (["grab", raw, "--n", "1", "--timeout", "1"], cli.EXIT_UNREACHABLE),
        (["grab", raw, "--n", "1", "--timeout", "1", "--json"], cli.EXIT_UNREACHABLE),
        (["pull", raw, "--timeout", "1"], cli.EXIT_UNREACHABLE),
        (["pull", raw, "--timeout", "1", "--json"], cli.EXIT_UNREACHABLE),
    ):
        assert cli.main(argv) == expected_code
        out = capsys.readouterr().out
        assert "TopSecretX" not in out and "QuerySecret77" not in out
        assert "***" in out


def test_cli_grab_output_masks_url_query_token(tmp_path, capsys, monkeypatch):
    url = "rtsp://admin:TopSecretX@10.0.0.5:554/live?token=QuerySecret77"
    frame = {
        "path": str(tmp_path / "frame_001_00.00s.jpg"),
        "timestamp": 0.0,
        "target_seconds": 0.0,
        "frame_index": 0,
        "width": 320,
        "height": 240,
        "size_bytes": 1234,
    }
    monkeypatch.setattr(si, "grab_frames", lambda *a, **k: [dict(frame)])
    assert cli.main(["grab", url, "--n", "1", "--json"]) == cli.EXIT_OK
    out = capsys.readouterr().out
    assert "QuerySecret77" not in out and "TopSecretX" not in out
    assert "token=***" in out
    payload = json.loads(out)
    assert payload["url"] == "rtsp://admin:***@10.0.0.5:554/live?token=***"
    assert cli.main(["grab", url, "--n", "1"]) == cli.EXIT_OK
    assert "QuerySecret77" not in capsys.readouterr().out


# ---------------------------------------------------------------------------
# r889 / AUDIT_CODE_r883 P2-9：_with_deadline 超时后取消 + 释放 capture
# ---------------------------------------------------------------------------
class _BlockingCapture:
    """read() 卡到 release() 才返回；用于模拟不守 cv2 timeout 的流。"""

    def __init__(self) -> None:
        self.released = threading.Event()
        self.release_calls = 0

    def isOpened(self) -> bool:
        return True

    def read(self):
        self.released.wait(5.0)
        return False, None

    def get(self, _prop):
        return 0

    def release(self) -> None:
        self.release_calls += 1
        self.released.set()


def _io_threads() -> list[threading.Thread]:
    return [t for t in threading.enumerate() if t.name == "stream-ingest-io" and t.is_alive()]


def test_with_deadline_sets_cancel_and_calls_on_timeout():
    cancel = threading.Event()
    calls: list[int] = []
    release = threading.Event()
    seen: dict = {}

    def slow() -> None:
        seen["daemon"] = threading.current_thread().daemon
        release.wait(5.0)

    started = time.perf_counter()
    finished, value, error = si._with_deadline(
        slow, 0.1, cancel_event=cancel,
        on_timeout=lambda: (calls.append(1), release.set()),
    )
    elapsed = time.perf_counter() - started
    assert finished is False and value is None and error is None
    assert cancel.is_set() is True, "超时后必须通知 worker 取消"
    assert calls == [1], "on_timeout 清理回调必须恰好调用一次"
    assert seen.get("daemon") is True, "worker 必须是 daemon，进程退出不能被它拖住"
    assert elapsed < 1.5, f"超时后不应久等，实际 {elapsed:.2f}s"


def test_probe_timeout_releases_capture_and_unblocks_read(monkeypatch):
    fake = _BlockingCapture()
    monkeypatch.setattr(si, "_open_capture", lambda *a, **k: (fake, ""))

    result = si.probe("http://127.0.0.1:9/x.mp4", timeout=0.2, allow_ffprobe=False)
    assert result["reachable"] is False
    assert "超时" in result["error"]
    assert fake.released.is_set(), "超时后 read 必须被 release 叫醒"
    assert fake.release_calls >= 1

    deadline = time.perf_counter() + 2.0
    while _io_threads() and time.perf_counter() < deadline:
        time.sleep(0.02)
    assert not _io_threads(), "探测超时后 stream-ingest-io 线程不应仍在运行"


def test_probe_timeout_during_open_releases_late_capture(monkeypatch):
    fake = _BlockingCapture()
    gate = threading.Event()

    def slow_open(*_a, **_k):
        gate.wait(5.0)
        return fake, ""

    monkeypatch.setattr(si, "_open_capture", slow_open)
    result = si.probe("http://127.0.0.1:9/x.mp4", timeout=0.2, allow_ffprobe=False)
    assert result["reachable"] is False
    assert "超时" in result["error"]

    # open 在超时之后才返回：worker 必须看到 cancel 并释放这个迟到的 capture
    gate.set()
    assert fake.released.wait(2.0), "迟到的 capture 必须被释放，不能泄漏句柄"
    deadline = time.perf_counter() + 2.0
    while _io_threads() and time.perf_counter() < deadline:
        time.sleep(0.02)
    assert not _io_threads()


@requires_cv2
def test_grab_frames_timeout_during_open_releases_late_capture(monkeypatch):
    fake = _BlockingCapture()
    gate = threading.Event()

    def slow_open(*_a, **_k):
        gate.wait(5.0)
        return fake, ""

    monkeypatch.setattr(si, "_open_capture", slow_open)
    with pytest.raises(si.StreamNotReachableError):
        si.grab_frames("http://127.0.0.1:9/x.mp4", n=1, timeout=0.2)

    gate.set()
    assert fake.released.wait(2.0), "grab_frames 超时后迟到的 capture 也必须释放"
    deadline = time.perf_counter() + 2.0
    while _io_threads() and time.perf_counter() < deadline:
        time.sleep(0.02)
    assert not _io_threads()
