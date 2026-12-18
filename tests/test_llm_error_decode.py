"""HTTP error body decoding regression tests (GBK/UTF-16 gateways)."""
from llm import _decode_error_body


def test_utf8_error_body_preserved():
    text = '{"error":{"message":"max_tokens 取值范围[1,1024]"}}'
    assert _decode_error_body(text.encode("utf-8")) == text


def test_gbk_error_body_decoded_to_readable_chinese():
    text = "请求参数错误：max_tokens 取值范围[1,1024]"
    out = _decode_error_body(text.encode("gbk"))
    assert "max_tokens" in out
    assert "取值范围" in out
    assert "\ufffd" not in out


def test_gb18030_error_body_supported():
    text = "当前网络环境不支持，请检查参数"
    out = _decode_error_body(text.encode("gb18030"))
    assert "当前网络环境不支持" in out


def test_utf16_bom_error_body_supported():
    text = "请求失败：模型不存在"
    out = _decode_error_body(text.encode("utf-16"))
    assert "请求失败" in out
    assert "\ufffd" not in out


def test_truncates_and_never_raises_on_bad_bytes():
    out = _decode_error_body(bytes([0xFF, 0xFE, 0x00, 0xD8]) + b"x" * 1000)
    assert isinstance(out, str)
    assert len(out) <= 500
    assert _decode_error_body(b"") == ""
