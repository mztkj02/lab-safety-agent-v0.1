"""本机 http 主机判定的唯一实现（R4-LF-07：四处 allowlist 不一致）。

llm.is_insecure_remote_http / model_dispatcher._is_insecure_remote_http /
server.validate_llm_base_url / model_roles 的 local 判定都走这里。
"""
from __future__ import annotations

import ipaddress

LOCAL_HTTP_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0", "host.docker.internal"}


def is_local_http_host(host: str) -> bool:
    host = (host or "").strip().lower().rstrip(".")
    if not host:
        return False
    if host in LOCAL_HTTP_HOSTS or host.endswith(".localhost"):
        return True
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    mapped = getattr(addr, "ipv4_mapped", None)
    if mapped is not None:
        addr = mapped
    return bool(addr.is_loopback or addr.is_unspecified)
