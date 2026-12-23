"""r896 P1: at-rest API-key protection (Windows DPAPI; optional keyring/env refs).

Stored forms:
- ``dpapi:v1:<urlsafe-base64>``  — Windows DPAPI, CurrentUser scope.
- ``keyring:v1:<account>``       — OS keyring fallback (if the ``keyring`` package exists).
- ``env:v1:<VAR_NAME>``          — reference to an environment variable (read-only design).
- anything else                  — legacy plaintext, accepted on read and migrated by callers.

No home-grown XOR. Losing DPAPI access (another Windows user/machine) means the
ciphertext is undecryptable; callers must treat that as "no key", never as a key.
"""
from __future__ import annotations

import base64
import os
from typing import Any

DPAPI_PREFIX = "dpapi:v1:"
KEYRING_PREFIX = "keyring:v1:"
ENV_PREFIX = "env:v1:"
KEYRING_SERVICE = "lab-safety-agent-v0.1"

_PROTECTED_FAMILIES = ("dpapi:", "keyring:", "env:", "vault:")


class SecretStoreError(RuntimeError):
    """Base error for the secret-storage layer."""


class SecretStoreUnavailable(SecretStoreError):
    """No secure backend is available for writing a secret."""


class SecretDecryptError(SecretStoreError):
    """A stored token is damaged/unsupported, or belongs to another user/machine."""


def looks_like_protected_secret(value: Any) -> bool:
    """True for any value in the protected-token namespace (known or future version)."""
    text = str(value or "").strip()
    return any(text.startswith(prefix) for prefix in _PROTECTED_FAMILIES)


def _dpapi(data: bytes, *, protect: bool) -> bytes:
    """Call CryptProtectData / CryptUnprotectData with the current Windows user scope."""
    import ctypes
    from ctypes import wintypes

    class _DataBlob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    in_blob = _DataBlob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out_blob = _DataBlob()
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    if protect:
        fn = crypt32.CryptProtectData
        fn.argtypes = [
            ctypes.POINTER(_DataBlob), ctypes.c_wchar_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_DataBlob),
        ]
        fn.restype = wintypes.BOOL
        ok = fn(ctypes.byref(in_blob), None, None, None, None, 0x1, ctypes.byref(out_blob))
    else:
        fn = crypt32.CryptUnprotectData
        fn.argtypes = [
            ctypes.POINTER(_DataBlob), ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_DataBlob),
        ]
        fn.restype = wintypes.BOOL
        ok = fn(ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob))
    if not ok:
        err = ctypes.get_last_error()
        raise OSError(err, ctypes.FormatError(err).strip())
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        kernel32.LocalFree(out_blob.pbData)


def _keyring_set(secret: str, account: str) -> None:
    try:
        import keyring  # type: ignore
    except Exception:
        raise SecretStoreUnavailable(
            "当前系统没有可用的 DPAPI/keyring，无法安全保存 API Key；"
            "请改用 env:v1:<环境变量名> 引用（不落明文）"
        ) from None
    try:
        keyring.set_password(KEYRING_SERVICE, account, secret)
    except Exception:
        raise SecretStoreUnavailable("OS keyring 写入失败，API Key 未保存") from None


def _keyring_get(account: str) -> str:
    try:
        import keyring  # type: ignore
    except Exception:
        raise SecretDecryptError("OS keyring 不可用，无法读取该 API Key 引用") from None
    try:
        value = keyring.get_password(KEYRING_SERVICE, account)
    except Exception:
        raise SecretDecryptError("OS keyring 读取失败") from None
    if value is None:
        raise SecretDecryptError("OS keyring 中没有该 API Key 条目")
    return str(value)


VAULT_PREFIX = "vault:v1:"
_vault = None


def unlock_vault(password, existing=()):
    """Unlock one local vault. Keep only the derived key in this process."""
    global _vault
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

    if _vault is not None:
        raise SecretStoreError("密钥库已解锁")
    if len(password) < 12:
        raise SecretStoreError("独立密码至少需要 12 个字符")
    try:
        salt = os.urandom(16)
        if existing:
            salt = base64.urlsafe_b64decode(existing[0].split(":")[2])
        if len(salt) != 16:
            raise ValueError
        tag = VAULT_PREFIX + base64.urlsafe_b64encode(salt).decode("ascii") + ":"
        kdf = Scrypt(salt=salt, length=32, n=2**17, r=8, p=1)
        box = Fernet(base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8"))))
        for token in existing:
            if not token.startswith(tag):
                raise ValueError
            box.decrypt(token[len(tag):].encode("ascii"))
    except Exception:
        raise SecretDecryptError("解锁失败，密码不正确或密文已损坏") from None
    _vault = (tag, box)


def prepare_local_vault(root):
    import json
    from getpass import getpass

    tokens = []
    for name in ("llm_config.json", "llm_profiles.json"):
        path = root / "configs" / name
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            for entry in [data, *data.get("profiles", [])]:
                token = str(entry.get("api_key") or "")
                if token.startswith("vault:"):
                    tokens.append(token)
    if not tokens and os.name == "nt":
        try:
            if _dpapi(_dpapi(b"test", protect=True), protect=False) == b"test":
                return
        except Exception:
            pass
    if not tokens:
        print("系统加密不可用。请新建独立密码，至少 12 个字符。请妥善保管，遗失后无法恢复密钥。")
    while True:
        password = getpass("解锁本地密钥库：" if tokens else "新建独立密码：")
        if not tokens and password != getpass("请重复独立密码："):
            print("两次输入不一致")
            continue
        try:
            unlock_vault(password, tokens)
            return
        except SecretStoreError as err:
            print(err)


def protect_secret(secret: Any, *, account: str = "default") -> str:
    """Encrypt a plaintext secret and return a versioned token (empty stays empty)."""
    text = str(secret or "")
    if not text:
        return ""
    if looks_like_protected_secret(text):
        return text.strip()  # idempotent: do not double-encrypt an existing token
    if os.name == "nt":
        try:
            blob = _dpapi(text.encode("utf-8"), protect=True)
            return DPAPI_PREFIX + base64.urlsafe_b64encode(blob).decode("ascii")
        except Exception:
            pass  # fall through to keyring if DPAPI is unavailable
    if _vault is not None:
        tag, box = _vault
        return tag + box.encrypt(text.encode("utf-8")).decode("ascii")
    _keyring_set(text, str(account or "default"))
    return KEYRING_PREFIX + str(account or "default")


def unprotect_secret(stored: Any, *, account: str = "default") -> str:
    """Turn a stored token into the in-memory plaintext; legacy plaintext passes through.

    Raises ``SecretDecryptError`` for damaged/unknown tokens instead of returning
    ciphertext as if it were the key. Never include the token in error messages.
    """
    token = str(stored or "").strip()
    if not token:
        return ""
    if token.startswith(VAULT_PREFIX):
        if _vault is None or not token.startswith(_vault[0]):
            raise SecretDecryptError("请通过 start_local_8023.cmd 解锁本地密钥库")
        tag, box = _vault
        try:
            return box.decrypt(token[len(tag):].encode("ascii")).decode("utf-8")
        except Exception:
            raise SecretDecryptError("密钥库密文无法解密") from None
    if token.startswith(DPAPI_PREFIX):
        if os.name != "nt":
            raise SecretDecryptError("DPAPI 密文只能在原来的 Windows 用户下解密")
        try:
            blob = base64.urlsafe_b64decode(token[len(DPAPI_PREFIX):].encode("ascii"))
            if not blob:
                raise ValueError("empty blob")
            return _dpapi(blob, protect=False).decode("utf-8")
        except Exception:
            raise SecretDecryptError("API Key 密文无法解密（可能已损坏，或来自其他 Windows 用户/机器）") from None
    if token.startswith(ENV_PREFIX):
        name = token[len(ENV_PREFIX):].strip()
        if not name or any(ch.isspace() for ch in name):
            raise SecretDecryptError("API Key 的环境变量引用格式不合法")
        value = os.environ.get(name)
        if value is None:
            raise SecretDecryptError(f"API Key 环境变量未设置：{name}")
        return str(value)
    if token.startswith(KEYRING_PREFIX):
        account = token[len(KEYRING_PREFIX):].strip()
        if not account:
            raise SecretDecryptError("API Key 的 keyring 引用格式不合法")
        return _keyring_get(account)
    if looks_like_protected_secret(token):
        raise SecretDecryptError("不支持的 API Key 密文格式/版本")
    return token  # legacy plaintext, accepted only for in-memory read + migration
