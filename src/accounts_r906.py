# -*- coding: utf-8 -*-
"""r906 LabScope 多账号 / 会话 / 登录门禁（仅标准库 + 已装 Flask）。

启用方式（lead 在 app/server.py::create_app 中接线）::

    import accounts_r906
    accounts_r906.install_accounts_access(app, project_root)   # SAFETY_ACCOUNTS_R906 != 1 时 no-op

默认关闭。与 r904 单密钥门禁互斥：两者都开时 install 抛 AccountsConfigError。
不依赖任何新包，不启动服务/隧道，不写日志文件。状态全部在本模块自己的 SQLite 中：

    <project_root>/configs/accounts_r906.sqlite3
      （可用 SAFETY_ACCOUNTS_R906_DB 覆盖；测试务必指向 tmp）

公开 HTTP（启用后）：
    GET  /login                    用户名+密码登录页（自包含，支持 ?next=）
                                   空库 + 本机 localhost 时改为「首次使用：创建 OP（群主）」表单
    POST /api/auth/setup           空库本机首次使用向导（严格同源；成功后自动登录为 owner）
    POST /api/auth/login           {username,password,next?} -> {ok,next} + 会话 cookie
    POST /api/auth/logout          需会话 + X-CSRF-Token
    GET  /api/auth/status          已登录才返回 user + csrf_token
    POST /api/auth/change_password {current_password,new_password}（全部会话撤销）
    GET  /accounts                 账号管理页（自包含 HTML；owner/admin）
    GET  /members                  实验室成员名单（自包含 HTML；任意已登录账号只读）
    GET  /api/lab_members          实验室成员名单 JSON（任意已登录账号只读；/api/accounts/roster 为别名）
    GET  /api/accounts             owner 看全部；admin 只看可管理的普通成员
    POST /api/accounts             owner/admin {username,password,display_name?,role?,must_change_password?}
    PATCH /api/accounts/<id>       owner/admin {enabled?,role?,display_name?}
    POST /api/accounts/<id>/reset_password  owner/admin {password,must_change_password?}

角色（QQ 群式三层）：owner（OP/群主）> admin（管理员）> member（普通成员）。
  * owner：管理除自己外的 admin/member，可提/撤管理员、停用/启用、重置密码、改显示名；
    不能把任何账号设为 owner（系统只保留一名 owner），不能禁用/降权自己，可改自己的显示名。
  * admin：只能管理 member（新增成员、停用/启用、重置密码、改显示名），不能改角色，
    不能管理 owner/admin，也不能给自己或他人提权。
  * member：不能访问账号管理 API/页面；可读 /api/lab_members（及 /members）与操作日志。
  * 系统始终至少保留一名启用的 owner；权限不足统一 HTTP 403。
  * 旧库（users CHECK 仅 admin/member）在 initialize() 中自动、原子迁移：
    保留哈希/sessions/外键/自增序列；若没有 owner 且有启用的 admin，把最早的一名提升为 owner。

给 lead 的公共 API：
    install_accounts_access(app, project_root) -> bool
    get_authenticated_user() -> dict | None    （flask.g.user 的同一份公开字段）
    get_csrf_token() -> str | None
    get_db_path(project_root) -> Path
    AccountStore(db_path)                     （list_users/create_user/set_enabled/reset_password/set_role/...）
    register_audit_sink(fn) -> unregister；set_audit_sink(fn)（后接审计模块用）
    init_admin(project_root, username, password, display_name)（首个 owner，仅空库）
    CLI: python src/accounts_r906.py init-admin --root . --username admin --display-name 群主

请求期间注入 flask.g：g.user（dict：id/username/display_name/role/enabled/
must_change_password/created_at/updated_at）、g.csrf_token、g.account_session
（csrf_token/sid_hash/expires_in_seconds，永不暴露原始 sid）。****不会自动覆盖 reviewer 等
业务字段****：各写路由仍须自己从 g.user 取当前操作人。

时间统一为 UTC epoch 秒（REAL）。sessions 只存 sha256(sid)。密码哈希只存 PBKDF2。
审计 sink 调用约定（同步、尽力而为，异常被吞掉，避免伤登录/写操作）::

    sink(event, actor=<public user dict|None>, target=<public user dict|None>,
         summary=str, status="success"|"failure", **details)

事件名：login_success / login_failed / logout / account_created / account_updated /
account_password_reset / account_password_changed。details 只放白名单字段
（ip、尝试的用户名、changes 等）；绝不包含密码、密码哈希、cookie、sid、csrf token。
事件在对应 DB 写成功提交之后才发出。审计落库若需要与业务原子，由 lead 的审计模块决定；
本模块只保证“若写失败则不发事件”，不保证 sink 失败会回滚账号操作。
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import sqlite3
import sys
import threading
import time
from collections import deque
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlencode, urlsplit

ENABLED_ENV = "SAFETY_ACCOUNTS_R906"
DB_ENV = "SAFETY_ACCOUNTS_R906_DB"
DB_REL = Path("configs") / "accounts_r906.sqlite3"
COOKIE_NAME_SECURE = "__Host-labscope_account"
COOKIE_NAME_INSECURE = "labscope_account_insecure_test"
CSRF_COOKIE_NAME = "labscope_csrf"

PBKDF2_ITERATIONS = 600_000
PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 1024
SALT_BYTES = 16
DEFAULT_IDLE_SECONDS = 8 * 3600
DEFAULT_ABSOLUTE_SECONDS = 24 * 3600
SESSION_ID_BYTES = 32

_HTTP_UNSAFE_EXEMPT = ("GET", "HEAD", "OPTIONS")
_PUBLIC_PATHS = frozenset({
    "/login", "/api/auth/login", "/api/auth/setup", "/api/auth/status",
    "/robots.txt", "/favicon.ico",
})
# must_change_password=true 时仍可用的已认证 API（退出/改密/查询状态）。
_MUST_CHANGE_ALLOWED = frozenset({
    "/api/auth/status", "/api/auth/logout", "/api/auth/change_password",
})
_UNSET = object()

# 这些配置类路径的写请求只允许 OP/群主（role=owner）；普通业务写操作不受影响。
OWNER_ONLY_WRITE_PREFIXES = (
    "/api/settings",
    "/api/prompt_templates",
    "/api/fusion_sources",
    "/api/profiles",
    "/api/preferences",
    "/api/promote",
    "/api/rollback",
    "/api/retention",
    "/api/feedback-tuning",
    "/api/remote-access",
)

# QQ 群式三层权限：owner（OP/群主）> admin（管理员）> member（普通成员）。
ROLE_OWNER = "owner"
ROLE_ADMIN = "admin"
ROLE_MEMBER = "member"
ROLES = (ROLE_OWNER, ROLE_ADMIN, ROLE_MEMBER)
# 页面/审计里的中文标签（页面徽标用短标签 OP/管理员/成员）。
ROLE_LABELS = {ROLE_OWNER: "OP（群主）", ROLE_ADMIN: "管理员", ROLE_MEMBER: "成员"}
MANAGER_ROLES = (ROLE_OWNER, ROLE_ADMIN)


def is_owner_only_write(method, path) -> bool:
    """判断请求是否为“只有 OP（owner）可改”的配置写操作。

    API 路径按段前缀匹配（含所有子路径），GET/HEAD/OPTIONS 视为只读放行。
    这里会把重复斜杠、点段与百分号编码归一化，避免借路径变形绕过权限门禁。
    """
    if str(method or "").upper() in _HTTP_UNSAFE_EXEMPT:
        return False
    from urllib.parse import unquote
    import posixpath

    raw = str(path or "").split("?", 1)[0].split("#", 1)[0]
    raw = unquote(raw).replace("\\", "/")
    raw = re.sub(r"/+", "/", raw)
    if not raw.startswith("/"):
        raw = "/" + raw
    normal = posixpath.normpath(raw)
    for prefix in OWNER_ONLY_WRITE_PREFIXES:
        if normal == prefix or normal.startswith(prefix + "/"):
            return True
    return False


class AccountsError(RuntimeError):
    """账号模块的基础错误。"""


class AccountsConfigError(AccountsError):
    """配置/环境错误（包含 r904 冲突）。"""


class AccountValidationError(AccountsError):
    def __init__(self, message: str, code: str = "account_invalid_request"):
        super().__init__(message)
        self.code = code
        self.message = message


class DuplicateUsernameError(AccountsError):
    pass


class AccountNotFoundError(AccountsError):
    pass


class PasswordTooWeakError(AccountValidationError):
    def __init__(self, message: str = "密码至少需要 12 个字符"):
        super().__init__(message, "account_password_too_weak")


class InvalidCredentialsError(AccountsError):
    pass


class SelfActionForbiddenError(AccountsError):
    pass


class AccountPermissionError(PermissionError):
    """权限不足（统一映射为 HTTP 403；是 PermissionError 的子类，兼容旧 except）。"""


class LastOwnerError(AccountsError):
    pass


class SetupAlreadyDoneError(AccountsError):
    """首次使用向导只允许在空账号库成功一次（并发第二个请求得到 409）。"""


# 旧名字保留为别名（兼容既有调用方/测试）。
LastAdminError = LastOwnerError


# ---------------------------------------------------------------------------
# Env / path / password primitives
# ---------------------------------------------------------------------------
def _env_flag(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return bool(default)
    return raw.strip().lower() in ("1", "true", "yes", "on")


def is_enabled() -> bool:
    return _env_flag(ENABLED_ENV)


def get_db_path(project_root) -> Path:
    override = (os.getenv(DB_ENV) or "").strip()
    if override:
        return Path(override).expanduser()
    return Path(project_root) / DB_REL


def _env_seconds(name: str, default: int) -> int:
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return int(default)
    try:
        val = int(raw)
    except ValueError:
        raise AccountsConfigError("%s 必须是正整数秒" % name) from None
    if val < 1 or val > 365 * 24 * 3600:
        raise AccountsConfigError("%s 超出允许范围" % name)
    return val


def _env_login_delay() -> float:
    raw = (os.getenv("SAFETY_ACCOUNTS_LOGIN_DELAY_S") or "0").strip()
    try:
        val = float(raw)
    except ValueError:
        return 0.0
    return max(0.0, min(val, 10.0))


def _clean_username(username) -> str:
    if not isinstance(username, str):
        raise AccountValidationError("用户名格式不正确", "account_invalid_username")
    name = username.strip()
    if not (2 <= len(name) <= 64):
        raise AccountValidationError("用户名长度需为 2–64 个字符", "account_invalid_username")
    if any(ch.isspace() or ord(ch) < 32 or ch in "/\\" for ch in name):
        raise AccountValidationError("用户名不能包含空白或斜杠", "account_invalid_username")
    return name


def _clean_display_name(display_name, fallback: str) -> str:
    if display_name is None:
        display_name = fallback
    if not isinstance(display_name, str):
        raise AccountValidationError("显示名格式不正确", "account_invalid_display_name")
    name = display_name.strip()
    if not name:
        name = fallback.strip()
    # 现有 reviewer 字段上限 50 字符（events._review_text / server promote/rollback）。
    # 直接限制 display_name，避免 51–64 字的操作人写入 reviewer 时被 400。
    if not name or len(name) > 50 or any(ord(c) < 32 for c in name):
        raise AccountValidationError("显示名需为 1–50 个字符且不含控制字符", "account_invalid_display_name")
    return name


def _clean_role(role) -> str:
    if role not in ROLES:
        raise AccountValidationError("角色只能是 owner、admin 或 member", "account_invalid_role")
    return role


def _clean_enabled(value) -> int:
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int) and value in (0, 1):
        return value
    raise AccountValidationError("enabled 必须是布尔值", "account_invalid_enabled")


def _clean_flag(value, field: str) -> int:
    if value is None:
        return 0
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int) and value in (0, 1):
        return value
    raise AccountValidationError("%s 必须是布尔值" % field, "account_invalid_" + field)


def validate_password(password) -> str:
    if not isinstance(password, str) or len(password) < PASSWORD_MIN_LENGTH:
        raise PasswordTooWeakError("密码至少需要 %d 个字符" % PASSWORD_MIN_LENGTH)
    if len(password) > PASSWORD_MAX_LENGTH:
        raise PasswordTooWeakError("密码过长（最多 %d 个字符）" % PASSWORD_MAX_LENGTH)
    if any(ord(ch) == 0 for ch in password):
        raise PasswordTooWeakError("密码包含非法字符")
    return password


def hash_password(password: str, *, iterations: int = PBKDF2_ITERATIONS,
                  salt: bytes | None = None) -> str:
    """PBKDF2-HMAC-SHA256，16B 随机盐，32B 摘要；存算法+迭代数便于以后升级。"""
    if not isinstance(password, str):
        raise TypeError("password must be a string")
    salt = salt if salt is not None else secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations), dklen=32)
    return "pbkdf2_sha256$%d$%s$%s" % (int(iterations), salt.hex(), digest.hex())


def verify_password(password, stored_hash) -> bool:
    """恒定时间校验 PBKDF2 哈希；任何损坏/格式错误一律 False，不抛异常。"""
    candidate = password if isinstance(password, str) else ""
    try:
        algo, its, salt_hex, digest_hex = str(stored_hash).split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(its)
        if iterations < 100_000 or iterations > 5_000_000:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        if len(salt) < 8 or len(expected) != 32:
            return False
        got = hashlib.pbkdf2_hmac("sha256", candidate.encode("utf-8"), salt, iterations, dklen=32)
        return hmac.compare_digest(got, expected)
    except Exception:  # noqa: BLE001 - 损坏摘要一律拒绝
        return False


_DUMMY_LOCK = threading.Lock()
_DUMMY_HASH = None


def _dummy_hash() -> str:
    """不存在的用户名也做一次同成本 PBKDF2，降低用户名枚举的信号。"""
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        with _DUMMY_LOCK:
            if _DUMMY_HASH is None:
                _DUMMY_HASH = hash_password(secrets.token_urlsafe(24))
    return _DUMMY_HASH


def _public_user(row) -> dict:
    return {
        "id": int(row["id"]),
        "username": str(row["username"]),
        "display_name": str(row["display_name"]),
        "role": str(row["role"]),
        "enabled": bool(row["enabled"]),
        "must_change_password": bool(row["must_change_password"]),
        "created_at": float(row["created_at"]),
        "updated_at": float(row["updated_at"]),
    }


def _safe_next(raw) -> str:
    """仅允许站内相对路径，防开放重定向（沿用 r904 的思路）。"""
    s = str(raw or "").strip()
    if not s or len(s) > 2000:
        return "/"
    if any(ch in s for ch in ("\r", "\n", "\x00", "\\")):
        return "/"
    try:
        p = urlsplit(s)
    except Exception:  # noqa: BLE001
        return "/"
    if p.scheme or p.netloc:
        return "/"
    path = p.path or "/"
    if not path.startswith("/") or path.startswith("//"):
        return "/"
    if path == "/login":
        return "/"
    out = path
    if p.query:
        out += "?" + p.query
    return out


# ---------------------------------------------------------------------------
# Audit sinks
# ---------------------------------------------------------------------------
_AUDIT_LOCK = threading.Lock()
_AUDIT_SINKS: list = []


def register_audit_sink(sink):
    """追加一个审计接收器；返回 unregister 函数。可稍后（模块加载后）再注册。"""
    if not callable(sink):
        raise TypeError("audit sink must be callable")
    with _AUDIT_LOCK:
        if sink not in _AUDIT_SINKS:
            _AUDIT_SINKS.append(sink)

    def _unregister():
        with _AUDIT_LOCK:
            try:
                _AUDIT_SINKS.remove(sink)
            except ValueError:
                pass

    return _unregister


def set_audit_sink(sink):
    """替换所有现存的审计接收器（传 None 清空）；返回替换前的列表。"""
    global _AUDIT_SINKS
    if sink is not None and not callable(sink):
        raise TypeError("audit sink must be callable or None")
    with _AUDIT_LOCK:
        previous = list(_AUDIT_SINKS)
        _AUDIT_SINKS = [sink] if sink is not None else []
    return previous


def clear_audit_sinks() -> None:
    with _AUDIT_LOCK:
        _AUDIT_SINKS.clear()


def _emit_audit(event: str, *, actor=None, target=None, summary: str = "",
                status: str = "success", **details) -> None:
    with _AUDIT_LOCK:
        sinks = list(_AUDIT_SINKS)
    if not sinks:
        return
    actor_copy = dict(actor) if isinstance(actor, dict) else actor
    target_copy = dict(target) if isinstance(target, dict) else target
    summary_text = str(summary or "")[:500]
    for sink in sinks:
        try:
            sink(event, actor=actor_copy, target=target_copy, summary=summary_text,
                 status=status, **details)
        except Exception:  # noqa: BLE001 - 审计失败不能伤登录/账号操作
            pass


# ---------------------------------------------------------------------------
# SQLite store
# ---------------------------------------------------------------------------
_USERS_TABLE_SQL = """
CREATE TABLE {name} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'member' CHECK (role IN ('owner','admin','member')),
    enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)),
    must_change_password INTEGER NOT NULL DEFAULT 0 CHECK (must_change_password IN (0,1)),
    session_version INTEGER NOT NULL DEFAULT 1,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
"""
_USERS_COLUMNS = ("id, username, display_name, password_hash, role, enabled, "
                  "must_change_password, session_version, created_at, updated_at")
_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
""" + _USERS_TABLE_SQL.format(name="IF NOT EXISTS users") + """
CREATE TABLE IF NOT EXISTS sessions (
    sid_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token TEXT NOT NULL,
    session_version INTEGER NOT NULL,
    created_at REAL NOT NULL,
    last_seen_at REAL NOT NULL,
    idle_expires_at REAL NOT NULL,
    absolute_expires_at REAL NOT NULL,
    revoked_at REAL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user_r906 ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_abs_r906 ON sessions(absolute_expires_at);
"""

_ROLE_CHECK_RE = re.compile(r"CHECK\s*\(\s*role\s+IN\s*\(([^)]*)\)", re.IGNORECASE)


def _users_role_check_has_owner(conn) -> bool:
    """users 表存在且 role CHECK 已包含 owner 时返回 True（无需迁移）。"""
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='users'").fetchone()
    if row is None or not row["sql"]:
        return True  # 全新库，直接按新 schema 创建
    match = _ROLE_CHECK_RE.search(str(row["sql"]))
    return bool(match and "owner" in match.group(1).lower())


def _migrate_users_role_check(conn) -> bool:
    """旧库（role CHECK 仅 admin/member）→ 新 CHECK 的原子重建；返回是否迁移过。

    保留：全部行（含密码哈希、session_version、时间戳、自增 id）、sessions 表及
    其中会话、sessions→users 外键、sqlite_sequence 自增序列。只重建 users 表。
    必须在 autocommit 连接（isolation_level=None）且没有未结束事务时调用。
    """
    if _users_role_check_has_owner(conn):
        return False
    old_seq = None
    has_seq_table = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"
    ).fetchone() is not None
    before_count = int(conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"])
    conn.execute("PRAGMA foreign_keys=OFF")  # 必须在事务外；否则 DROP users 会级联删 sessions
    try:
        conn.execute("BEGIN IMMEDIATE")
        if has_seq_table:
            seq_row = conn.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='users'").fetchone()
            if seq_row is not None:
                old_seq = int(seq_row["seq"])
        conn.execute(_USERS_TABLE_SQL.format(name="users_r906_new"))
        conn.execute(
            "INSERT INTO users_r906_new (%s) SELECT %s FROM users" % (_USERS_COLUMNS, _USERS_COLUMNS))
        after_copy = int(conn.execute(
            "SELECT COUNT(*) AS n FROM users_r906_new").fetchone()["n"])
        if after_copy != before_count:
            raise AccountsConfigError("账号库迁移校验失败：用户行数不一致")
        conn.execute("DROP TABLE users")
        conn.execute("ALTER TABLE users_r906_new RENAME TO users")
        if old_seq is not None:
            conn.execute("DELETE FROM sqlite_sequence WHERE name='users'")
            conn.execute("INSERT INTO sqlite_sequence(name, seq) VALUES('users', ?)", (old_seq,))
        conn.execute("COMMIT")
    except Exception:
        try:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
        except Exception:  # noqa: BLE001
            pass
        raise
    finally:
        conn.execute("PRAGMA foreign_keys=ON")
    violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise AccountsConfigError("账号库迁移后外键校验失败")
    return True


class AccountStore:
    """每操作新建并关闭 sqlite3 连接；写操作用 BEGIN IMMEDIATE 串行化。"""

    def __init__(self, db_path):
        self.db_path = Path(db_path)

    # -- connections / schema ------------------------------------------------
    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=8.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=8000")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    @staticmethod
    def _rollback(conn) -> None:
        try:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
        except Exception:  # noqa: BLE001
            pass

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = self._connect()
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            # 旧库自动迁移（幂等）：只在 role CHECK 不含 owner 时重建 users 表。
            _migrate_users_role_check(conn)
            conn.executescript(_SCHEMA_SQL)
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT value FROM meta WHERE key='session_secret'").fetchone()
            if row is None or len(str(row["value"])) < 32:
                if row is not None:
                    conn.execute("DELETE FROM meta WHERE key='session_secret'")
                conn.execute("INSERT INTO meta(key, value) VALUES('session_secret', ?)",
                             (secrets.token_hex(32),))
            # 迁移后若没有任何 owner：把最早的一名启用 admin 提升为 owner（空库不创建）。
            owner_n = int(conn.execute(
                "SELECT COUNT(*) AS n FROM users WHERE role='owner'").fetchone()["n"])
            if owner_n == 0:
                candidate = conn.execute(
                    "SELECT id FROM users WHERE role='admin' AND enabled=1 "
                    "ORDER BY id ASC, created_at ASC LIMIT 1").fetchone()
                if candidate is not None:
                    conn.execute(
                        "UPDATE users SET role='owner', updated_at=? WHERE id=?",
                        (time.time(), int(candidate["id"])))
            conn.execute("COMMIT")
        except Exception:
            self._rollback(conn)
            raise
        finally:
            conn.close()
        try:
            os.chmod(self.db_path, 0o600)
        except OSError:
            pass

    def get_session_secret(self) -> str:
        conn = self._connect()
        try:
            row = conn.execute("SELECT value FROM meta WHERE key='session_secret'").fetchone()
        finally:
            conn.close()
        secret = str(row["value"]) if row is not None else ""
        if len(secret) < 32:
            raise AccountsConfigError("账号库缺少 session_secret，请重新初始化账号库")
        return secret

    def count_users(self) -> int:
        conn = self._connect()
        try:
            return int(conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"])
        finally:
            conn.close()

    def list_users(self) -> list:
        conn = self._connect()
        try:
            rows = conn.execute("SELECT * FROM users ORDER BY id ASC").fetchall()
        finally:
            conn.close()
        return [_public_user(r) for r in rows]

    def list_roster(self) -> list:
        """安全的实验室成员名单（任意已登录账号可读）。

        仅 id/username/display_name/role/enabled/created_at/last_seen/
        online/online_devices；
        绝不包含 password_hash、session/CSRF/sid、must_change_password 等字段。
        last_seen 取该用户 sessions.last_seen_at 的最大值（没有会话记录则 None）。
        online_devices 只统计当前有效会话：未撤销、未过期（空闲+绝对）、
        session_version 匹配且账号启用；online 即 online_devices > 0。
        """
        now = time.time()
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT u.id, u.username, u.display_name, u.role, u.enabled, u.created_at, "
                "(SELECT MAX(s.last_seen_at) FROM sessions s WHERE s.user_id = u.id) AS last_seen, "
                "(SELECT COUNT(*) FROM sessions s WHERE s.user_id = u.id "
                " AND s.revoked_at IS NULL AND s.session_version = u.session_version "
                " AND s.idle_expires_at > ? AND s.absolute_expires_at > ? "
                " AND u.enabled = 1) AS online_devices "
                "FROM users u ORDER BY u.id ASC",
                (now, now),
            ).fetchall()
        finally:
            conn.close()
        roster = []
        for r in rows:
            devices = int(r["online_devices"] or 0)
            roster.append({
                "id": int(r["id"]),
                "username": str(r["username"]),
                "display_name": str(r["display_name"]),
                "role": str(r["role"]),
                "enabled": bool(r["enabled"]),
                "online": bool(r["enabled"]) and devices > 0,
                "online_devices": devices,
                "created_at": float(r["created_at"]),
                "last_seen": None if r["last_seen"] is None else float(r["last_seen"]),
            })
        return roster

    def get_user(self, user_id):
        try:
            uid = int(user_id)
        except (TypeError, ValueError):
            return None
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        finally:
            conn.close()
        return _public_user(row) if row is not None else None

    def get_user_by_username(self, username):
        if not isinstance(username, str) or not username.strip():
            return None
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM users WHERE username = ? COLLATE NOCASE",
                               (username.strip(),)).fetchone()
        finally:
            conn.close()
        return _public_user(row) if row is not None else None

    @staticmethod
    def _insert_user(conn, username: str, display_name: str, password_hash: str,
                     role: str, enabled: int, must_change_password: int, now: float) -> int:
        cur = conn.execute(
            "INSERT INTO users (username, display_name, password_hash, role, enabled, "
            "must_change_password, session_version, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)",
            (username, display_name, password_hash, role, int(enabled),
             int(must_change_password), now, now),
        )
        return int(cur.lastrowid)

    def create_user(self, username, password, display_name=None, role="member",
                    must_change_password=False, enabled=True, actor_id=None) -> dict:
        """创建账号。actor_id 不为 None 时按操作人角色鉴权（HTTP 路由总是传入）；
        仅受信内部调用可省略 actor_id（仍受唯一 owner 约束）。"""
        name = _clean_username(username)
        display = _clean_display_name(display_name, name)
        role = _clean_role(role)
        must = _clean_flag(must_change_password, "must_change_password")
        enabled_i = _clean_enabled(enabled)
        now = time.time()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            try:
                if actor_id is not None:
                    actor = self._actor_row(conn, actor_id)
                    if actor["role"] == ROLE_ADMIN and role != ROLE_MEMBER:
                        raise AccountPermissionError(
                            "权限不足：管理员只能新增普通成员账号")
                    if actor["role"] == ROLE_OWNER and role == ROLE_OWNER:
                        raise AccountPermissionError(
                            "不能创建 OP（群主）账号：系统只保留一名 owner")
                if role == ROLE_OWNER:
                    existing_owner = conn.execute(
                        "SELECT 1 FROM users WHERE role='owner' LIMIT 1").fetchone()
                    if existing_owner is not None:
                        raise AccountPermissionError(
                            "不能将账号设为 OP（群主）：系统只保留一名 owner")
                validate_password(password)
                ph = hash_password(password)
                new_id = self._insert_user(conn, name, display, ph, role, enabled_i, must, now)
            except sqlite3.IntegrityError as exc:
                self._rollback(conn)
                raise DuplicateUsernameError("用户名已存在（不区分大小写）") from exc
            row = conn.execute("SELECT * FROM users WHERE id=?", (new_id,)).fetchone()
            conn.execute("COMMIT")
            return _public_user(row)
        except Exception:
            self._rollback(conn)
            raise
        finally:
            conn.close()

    def create_first_admin(self, username, password, display_name="管理员",
                           must_change_password=False) -> dict:
        """仅空账号库允许创建唯一 owner。

        本机 CLI init-admin 与 HTTP 首次使用向导 /api/auth/setup 都会调用它；
        并发时由 BEGIN IMMEDIATE 内的 COUNT(*) 保证只有第一个请求成功。
        """
        name = _clean_username(username)
        validate_password(password)
        display = _clean_display_name(display_name, "管理员")
        must = _clean_flag(must_change_password, "must_change_password")
        ph = hash_password(password)
        now = time.time()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            n = int(conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"])
            if n > 0:
                self._rollback(conn)
                raise SetupAlreadyDoneError("账号库已有账号，首次设置只允许在空库使用")
            new_id = self._insert_user(conn, name, display, ph, ROLE_OWNER, 1, must, now)
            row = conn.execute("SELECT * FROM users WHERE id=?", (new_id,)).fetchone()
            conn.execute("COMMIT")
            return _public_user(row)
        except Exception:
            self._rollback(conn)
            raise
        finally:
            conn.close()

    def authenticate(self, username, password):
        """验证用户名/密码；失败（含禁用账号）一律返回 None。未知用户也做等成本 PBKDF2。"""
        name = username.strip() if isinstance(username, str) else ""
        row = None
        conn = self._connect()
        try:
            if name:
                row = conn.execute("SELECT * FROM users WHERE username = ? COLLATE NOCASE",
                                   (name,)).fetchone()
        finally:
            conn.close()
        stored = row["password_hash"] if row is not None else _dummy_hash()
        ok = verify_password(password if isinstance(password, str) else "", stored)
        if row is None or not ok or not bool(row["enabled"]):
            return None
        return _public_user(row)

    # -- account administration --------------------------------------------
    @staticmethod
    def _actor_row(conn, actor_id):
        """读取启用的操作人（owner/admin）；否则统一 AccountPermissionError（HTTP 403）。"""
        try:
            aid = int(actor_id)
        except (TypeError, ValueError):
            raise AccountPermissionError("需要已启用的管理员或 OP（群主）权限") from None
        row = conn.execute("SELECT * FROM users WHERE id=?", (aid,)).fetchone()
        if row is None or not bool(row["enabled"]) or row["role"] not in MANAGER_ROLES:
            raise AccountPermissionError("需要已启用的管理员或 OP（群主）权限")
        return row

    @staticmethod
    def _require_enabled_admin(conn, actor_id):
        """兼容旧调用名；返回操作人行，且允许 owner 或 admin。"""
        return AccountStore._actor_row(conn, actor_id)

    @staticmethod
    def _authorize_manage(actor, target, new_role: str) -> None:
        """三层权限核心规则（store 与 HTTP 共同依赖，不能被绕过）。

        owner：管理除自己外的 admin/member；可提/撤管理员；不能设第二个 owner；
               自己只允许改 display_name（不能禁用/降权）。
        admin：只能管理 member，不能改任何角色（含提权自己/他人）。
        """
        actor_role = str(actor["role"])
        target_role = str(target["role"])
        same_person = int(actor["id"]) == int(target["id"])
        if actor_role == ROLE_OWNER:
            if same_person:
                if new_role != target_role:
                    raise SelfActionForbiddenError("不能降低自己的 OP（群主）权限")
                return
            if target_role == ROLE_OWNER:
                raise AccountPermissionError("权限不足：不能管理其他 OP（群主）账号")
            if new_role == ROLE_OWNER:
                raise AccountPermissionError(
                    "不能将账号设为 OP（群主）：系统只保留一名 owner")
            return
        # 只有 admin 会到这里（manager guard 已确认）
        if target_role != ROLE_MEMBER:
            raise AccountPermissionError("权限不足：管理员只能管理普通成员账号")
        if new_role != target_role:
            raise AccountPermissionError("权限不足：管理员不能修改账号角色")

    def update_user(self, user_id, *, actor_id=None, enabled=_UNSET, role=_UNSET,
                    display_name=_UNSET) -> dict:
        """PATCH 的原子实现：禁用/改角色时同时 revoke 该用户全部会话。

        actor_id 不为 None 时强制 owner/admin/member 三层权限；actor_id=None 是受信内部
        调用（仍然执行最后一名启用 owner 的保护）。用 BEGIN IMMEDIATE 让
        “最后 owner”检查与更新在同一写锁内完成。
        """
        if enabled is not _UNSET:
            enabled = _clean_enabled(enabled)
        if role is not _UNSET:
            role = _clean_role(role)
        if display_name is not _UNSET:
            display_name = _clean_display_name(display_name, "")
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()
            if row is None:
                raise AccountNotFoundError("账号不存在")
            new_enabled = int(row["enabled"]) if enabled is _UNSET else int(enabled)
            new_role = str(row["role"]) if role is _UNSET else str(role)
            new_display = str(row["display_name"]) if display_name is _UNSET else str(display_name)
            if actor_id is not None:
                actor = self._actor_row(conn, actor_id)
                self._authorize_manage(actor, row, new_role)
                if int(actor["id"]) == int(row["id"]) and bool(row["enabled"]) and not new_enabled:
                    raise SelfActionForbiddenError("不能禁用自己的账号")
            # 不变量：系统最多一名 owner（任何调用路径都不允许把他人提为 owner）。
            if row["role"] != ROLE_OWNER and new_role == ROLE_OWNER:
                other_owner = conn.execute(
                    "SELECT 1 FROM users WHERE id<>? AND role='owner' LIMIT 1",
                    (int(row["id"]),)).fetchone()
                if other_owner is not None:
                    raise AccountPermissionError(
                        "不能将账号设为 OP（群主）：系统只保留一名 owner")
            was_owner = bool(row["enabled"]) and row["role"] == ROLE_OWNER
            will_owner = bool(new_enabled) and new_role == ROLE_OWNER
            if was_owner and not will_owner:
                others = conn.execute(
                    "SELECT COUNT(*) AS n FROM users WHERE id<>? AND enabled=1 AND role='owner'",
                    (int(row["id"]),),
                ).fetchone()["n"]
                if int(others) == 0:
                    raise LastOwnerError("系统至少需要保留一名启用的 OP（群主）")
            now = time.time()
            bump = (bool(row["enabled"]) and not new_enabled) or (new_role != row["role"])
            new_version = int(row["session_version"]) + (1 if bump else 0)
            conn.execute(
                "UPDATE users SET enabled=?, role=?, display_name=?, session_version=?, "
                "updated_at=? WHERE id=?",
                (new_enabled, new_role, new_display, new_version, now, int(row["id"])),
            )
            if bump:
                conn.execute(
                    "UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
                    (now, int(row["id"])),
                )
            updated = conn.execute("SELECT * FROM users WHERE id=?", (int(row["id"]),)).fetchone()
            conn.execute("COMMIT")
            return _public_user(updated)
        except Exception:
            self._rollback(conn)
            raise
        finally:
            conn.close()

    def set_enabled(self, user_id, enabled, *, actor_id=None) -> dict:
        return self.update_user(user_id, actor_id=actor_id, enabled=enabled)

    def set_role(self, user_id, role, *, actor_id=None) -> dict:
        return self.update_user(user_id, actor_id=actor_id, role=role)

    def reset_password(self, user_id, new_password, *, actor_id=None,
                       must_change_password=False) -> dict:
        must = _clean_flag(must_change_password, "must_change_password")
        now = time.time()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()
            if row is None:
                raise AccountNotFoundError("账号不存在")
            if actor_id is not None:
                actor = self._actor_row(conn, actor_id)
                target_role = str(row["role"])
                if actor["role"] == ROLE_OWNER:
                    if int(actor["id"]) == int(row["id"]):
                        raise AccountPermissionError(
                            "不能通过账号管理重置自己的密码，请使用“修改密码”")
                    if target_role == ROLE_OWNER:
                        raise AccountPermissionError("权限不足：不能管理其他 OP（群主）账号")
                elif target_role != ROLE_MEMBER:
                    raise AccountPermissionError("权限不足：管理员只能管理普通成员账号")
            validate_password(new_password)
            ph = hash_password(new_password)
            conn.execute(
                "UPDATE users SET password_hash=?, must_change_password=?, "
                "session_version=session_version+1, updated_at=? WHERE id=?",
                (ph, must, now, int(row["id"])),
            )
            conn.execute(
                "UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
                (now, int(row["id"])),
            )
            updated = conn.execute("SELECT * FROM users WHERE id=?", (int(row["id"]),)).fetchone()
            conn.execute("COMMIT")
            return _public_user(updated)
        except Exception:
            self._rollback(conn)
            raise
        finally:
            conn.close()

    def change_password(self, user_id, current_password, new_password) -> dict:
        """用户自改密码：校验当前密码，成功后撤销该用户全部会话（需重新登录）。"""
        validate_password(new_password)
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()
        finally:
            conn.close()
        if row is None or not verify_password(current_password, row["password_hash"]):
            raise InvalidCredentialsError("当前密码不正确")
        old_hash = str(row["password_hash"])
        ph = hash_password(new_password)
        now = time.time()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row2 = conn.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()
            if row2 is None or str(row2["password_hash"]) != old_hash:
                raise InvalidCredentialsError("账号密码已变更，请重新操作")
            conn.execute(
                "UPDATE users SET password_hash=?, must_change_password=0, "
                "session_version=session_version+1, updated_at=? WHERE id=?",
                (ph, now, int(user_id)),
            )
            conn.execute(
                "UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
                (now, int(user_id)),
            )
            updated = conn.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()
            conn.execute("COMMIT")
            return _public_user(updated)
        except Exception:
            self._rollback(conn)
            raise
        finally:
            conn.close()

    # -- sessions -----------------------------------------------------------
    def create_session(self, user_id, *, idle_seconds: int, absolute_seconds: int) -> dict:
        sid = secrets.token_urlsafe(SESSION_ID_BYTES)  # 32 random bytes
        sid_hash = hashlib.sha256(sid.encode("utf-8")).hexdigest()
        csrf = secrets.token_urlsafe(32)
        now = time.time()
        idle_exp = now + int(idle_seconds)
        abs_exp = now + int(absolute_seconds)
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT id, enabled, session_version FROM users WHERE id=?",
                               (int(user_id),)).fetchone()
            if row is None or not bool(row["enabled"]):
                raise AccountsError("账号不存在或已禁用")
            conn.execute(
                "INSERT INTO sessions (sid_hash, user_id, csrf_token, session_version, "
                "created_at, last_seen_at, idle_expires_at, absolute_expires_at, revoked_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)",
                (sid_hash, int(row["id"]), csrf, int(row["session_version"]), now, now,
                 idle_exp, abs_exp),
            )
            conn.execute("COMMIT")
        except Exception:
            self._rollback(conn)
            raise
        finally:
            conn.close()
        return {"sid": sid, "sid_hash": sid_hash, "csrf_token": csrf,
                "idle_expires_at": idle_exp, "absolute_expires_at": abs_exp,
                "expires_in_seconds": int(abs_exp - now)}

    def get_session(self, sid, *, idle_seconds: int):
        """查 DB + session_version，滑动空闲过期；失效时 revoke 并返回 None。"""
        if not isinstance(sid, str) or not sid or len(sid) > 512:
            return None
        sid_hash = hashlib.sha256(sid.encode("utf-8")).hexdigest()
        now = time.time()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT s.sid_hash, s.csrf_token AS s_csrf, s.session_version AS s_version, "
                "s.idle_expires_at AS s_idle, s.absolute_expires_at AS s_abs, "
                "s.revoked_at AS s_revoked, u.id AS u_id, u.username AS u_username, "
                "u.display_name AS u_display_name, u.role AS u_role, u.enabled AS u_enabled, "
                "u.must_change_password AS u_must, u.created_at AS u_created, "
                "u.updated_at AS u_updated, u.session_version AS u_version "
                "FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.sid_hash=?",
                (sid_hash,),
            ).fetchone()
            if row is None:
                conn.execute("COMMIT")
                return None
            valid = (
                row["s_revoked"] is None
                and bool(row["u_enabled"])
                and int(row["s_version"]) == int(row["u_version"])
                and now < float(row["s_idle"])
                and now < float(row["s_abs"])
            )
            if not valid:
                if row["s_revoked"] is None:
                    conn.execute(
                        "UPDATE sessions SET revoked_at=? WHERE sid_hash=? AND revoked_at IS NULL",
                        (now, sid_hash),
                    )
                conn.execute("COMMIT")
                return None
            new_idle = min(now + float(idle_seconds), float(row["s_abs"]))
            conn.execute(
                "UPDATE sessions SET last_seen_at=?, idle_expires_at=? "
                "WHERE sid_hash=? AND revoked_at IS NULL",
                (now, new_idle, sid_hash),
            )
            conn.execute("COMMIT")
            user = {
                "id": int(row["u_id"]),
                "username": str(row["u_username"]),
                "display_name": str(row["u_display_name"]),
                "role": str(row["u_role"]),
                "enabled": True,
                "must_change_password": bool(row["u_must"]),
                "created_at": float(row["u_created"]),
                "updated_at": float(row["u_updated"]),
            }
            return {
                "user": user,
                "csrf_token": str(row["s_csrf"]),
                "sid_hash": sid_hash,
                "expires_at": float(row["s_abs"]),
                "expires_in_seconds": max(0, int(float(row["s_abs"]) - now)),
                "idle_expires_at": new_idle,
            }
        except Exception:
            self._rollback(conn)
            raise
        finally:
            conn.close()

    def revoke_session_hash(self, sid_hash: str) -> bool:
        if not sid_hash:
            return False
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            cur = conn.execute(
                "UPDATE sessions SET revoked_at=? WHERE sid_hash=? AND revoked_at IS NULL",
                (time.time(), str(sid_hash)),
            )
            conn.execute("COMMIT")
            return int(cur.rowcount) > 0
        except Exception:
            self._rollback(conn)
            raise
        finally:
            conn.close()

    def revoke_session(self, sid: str) -> bool:
        if not isinstance(sid, str) or not sid:
            return False
        return self.revoke_session_hash(hashlib.sha256(sid.encode("utf-8")).hexdigest())

    def revoke_all_sessions(self, user_id) -> int:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            cur = conn.execute(
                "UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
                (time.time(), int(user_id)),
            )
            conn.execute("COMMIT")
            return int(cur.rowcount)
        except Exception:
            self._rollback(conn)
            raise
        finally:
            conn.close()

    def force_logout(self, user_id, *, actor_id) -> int:
        """管理员/OP 强制下线目标账号的全部会话，返回本次撤销的会话数。

        授权与 update_user 同一层级：owner 可强制下线除自己外的 admin/member
        （不能动其他 owner）；admin 只能强制下线普通成员；member 无权限；
        任何人都不能对自己使用本接口。
        只写 sessions.revoked_at，不 bump session_version，因此目标可立即重新登录。
        """
        if actor_id is None:
            raise AccountPermissionError("需要已启用的管理员或 OP（群主）权限")
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            actor = self._actor_row(conn, actor_id)
            row = conn.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()
            if row is None:
                raise AccountNotFoundError("账号不存在")
            if int(actor["id"]) == int(row["id"]):
                raise SelfActionForbiddenError("不能强制下线自己的账号")
            actor_role = str(actor["role"])
            target_role = str(row["role"])
            if actor_role == ROLE_OWNER:
                if target_role == ROLE_OWNER:
                    raise AccountPermissionError("权限不足：不能管理其他 OP（群主）账号")
            elif actor_role == ROLE_ADMIN:
                if target_role != ROLE_MEMBER:
                    raise AccountPermissionError("权限不足：管理员只能管理普通成员账号")
            else:
                raise AccountPermissionError("需要已启用的管理员或 OP（群主）权限")
            cur = conn.execute(
                "UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
                (time.time(), int(row["id"])),
            )
            conn.execute("COMMIT")
            return int(cur.rowcount)
        except Exception:
            self._rollback(conn)
            raise
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# Rate limiter (process-local, atomic reservations so concurrency cannot bypass)
# ---------------------------------------------------------------------------
class LoginRateLimiter:
    """仅按 IP 与 (IP, 用户名) 两个维度限流；没有裸用户名跨 IP 锁、没有全站锁。

    每个维度：10 分钟窗口内最多 5 次“失败尝试”。并发请求在锁内先占用
    in-flight 配额（失败计数 + 在途数 < 上限才放行），终结时把在途转为
    失败记录或直接释放，因此并发不能绕过上限，也不会因一个 IP/一个账号
    的失败让其它 IP/其它用户被锁。

    acquire() 占一个在途名额；随后必须且只能调用一次 succeeded() 或
    failed() 释放它。acquire 返回 False 时不占用名额。
    """

    def __init__(self, *, ip_max: int = 5, ip_username_max: int = 5,
                 window_s: int = 600):
        self.ip_max = int(ip_max)
        self.ip_username_max = int(ip_username_max)
        self.window_s = int(window_s)
        self._lock = threading.Lock()
        self._failures: dict = {}
        self._inflight: dict = {}

    @staticmethod
    def _keys(ip: str, username: str) -> tuple:
        ip_key = str(ip or "unknown")
        user_key = str(username or "")
        return (("ip", ip_key), ("ip_user", ip_key, user_key))

    def _limits(self) -> tuple:
        return (self.ip_max, self.ip_username_max)

    def _prune(self, now: float) -> None:
        cutoff = now - self.window_s
        for table in (self._failures, self._inflight):
            stale = [k for k, dq in table.items() if (not dq) or dq[-1] < cutoff]
            for k in stale:
                table.pop(k, None)

    @staticmethod
    def _pop_oldest(dq) -> bool:
        if dq:
            dq.popleft()
            return True
        return False

    def acquire(self, ip: str, username: str, now: float | None = None) -> tuple:
        """返回 (allowed, retry_after_seconds)。成功时占用一次在途尝试配额。"""
        now = time.time() if now is None else float(now)
        with self._lock:
            self._prune(now)
            keys = self._keys(ip, username)
            for key, limit in zip(keys, self._limits()):
                failures = self._failures.get(key) or deque()
                inflight = self._inflight.get(key) or deque()
                total = len(failures) + len(inflight)
                if total >= limit:
                    stamps = []
                    if failures:
                        stamps.append(failures[0])
                    if inflight:
                        stamps.append(inflight[0])
                    retry = max(1, int(min(stamps) + self.window_s - now + 0.999))
                    return False, retry
            for key in keys:
                self._inflight.setdefault(key, deque()).append(now)
            return True, 0

    def _terminate(self, ip: str, username: str, *, failed: bool,
                   now: float | None = None) -> None:
        now = time.time() if now is None else float(now)
        with self._lock:
            self._prune(now)
            for key in self._keys(ip, username):
                inflight = self._inflight.get(key)
                released = self._pop_oldest(inflight) if inflight is not None else False
                if not released:
                    continue
                if failed:
                    self._failures.setdefault(key, deque()).append(now)

    def failed(self, ip: str, username: str, now: float | None = None) -> None:
        self._terminate(ip, username, failed=True, now=now)

    def succeeded(self, ip: str, username: str, now: float | None = None) -> None:
        self._terminate(ip, username, failed=False, now=now)


def _valid_ip(text: str) -> bool:
    try:
        ipaddress.ip_address(str(text).strip())
        return True
    except ValueError:
        return False


def _is_loopback_address(text) -> bool:
    value = str(text or "").strip().strip("[]")
    if not value:
        return False
    if value.lower() == "localhost":
        return True
    try:
        return bool(ipaddress.ip_address(value).is_loopback)
    except ValueError:
        return False


def _request_hostname(req) -> str:
    raw = str(getattr(req, "host", "") or "").strip()
    if not raw:
        return ""
    try:
        return str(urlsplit("//" + raw).hostname or "").lower()
    except ValueError:
        return ""


def _is_local_setup_request(req) -> bool:
    """首次向导的本机判定：Host 是回环名/IP 且直连 remote_addr 也是回环。

    只看 Host 与 remote_addr，不读取 X-Forwarded-For / CF-Connecting-IP 等
    客户端可控转发头。经隧道时 Host 为公网域名，因此不会命中；直连本机
    localhost/127.0.0.1/::1 才允许。

    另外，8011 隧道子进程由 r905 controller 设置 SAFETY_REMOTE_TUNNEL_CHILD=1；
    即使 Tunnelmole 客户端伪造 Host:127.0.0.1 让 remote_addr 看起来是回环，
    该环境变量也强制拒绝首次设置（只有普通 localhost 服务才允许）。
    """
    if str(os.getenv("SAFETY_REMOTE_TUNNEL_CHILD", "")).strip() == "1":
        return False
    hostname = _request_hostname(req)
    remote = str(getattr(req, "remote_addr", "") or "").strip()
    return _is_loopback_address(hostname) and _is_loopback_address(remote)


def _client_ip(req) -> str:
    """取可信的客户端 IP（用于登录限流与审计）。

    只有 ``remote_addr`` 是回环、且 ``Host`` 不是本机名（即确实经 Tunnel /
    本地反代转发）时才采用代理头；本机直连 localhost/127.0.0.1 完全忽略它们。
    不同通道的代理行为不同，必须由控制器通过 ``SAFETY_REMOTE_PROXY_CHANNEL``
    声明当前通道（未声明则不信任何转发头，安全降级为 remote_addr）：

    * tunnelmole：覆盖 ``X-Real-IP`` 并把真实 IP 追加到 XFF 末尾；优先 X-Real-IP，
      否则 XFF 最后一个合法 IP。客户端透传的 ``CF-Connecting-IP`` 不可信。
    * cloudflare：只信 Cloudflare 边缘覆盖的 ``CF-Connecting-IP``。
    * localhostrun：实测不往应用追加真实 IP，任何转发头都来自客户端，全部不信。
    * 其它/缺失：全部不信，退回 remote_addr（限流会落在共享回环键上，安全但不准）。
    """
    remote = (req.remote_addr or "").strip()
    if not _is_loopback_address(remote):
        return remote or "unknown"
    hostname = _request_hostname(req)
    if not hostname or _is_loopback_address(hostname):
        return remote or "unknown"
    channel = os.getenv("SAFETY_REMOTE_PROXY_CHANNEL", "").strip().lower()
    if channel == "tunnelmole":
        real = (req.headers.get("X-Real-IP") or "").strip()
        if real and _valid_ip(real):
            return real
        xff = str(req.headers.get("X-Forwarded-For") or "")
        for part in reversed(xff.split(",")):
            candidate = part.strip()
            if candidate and _valid_ip(candidate):
                return candidate
    elif channel == "cloudflare":
        cf = (req.headers.get("CF-Connecting-IP") or "").strip()
        if cf and _valid_ip(cf):
            return cf
    return remote or "unknown"


def _normalized_origin(value):
    """把 Origin/Referer 规整为 scheme://host[:port]；非法返回 None。"""
    val = str(value or "").strip()
    if not val or val.lower() == "null":
        return None
    try:
        p = urlsplit(val)
        port = p.port
        hostname = (p.hostname or "").lower()
    except Exception:  # noqa: BLE001
        return None
    scheme = (p.scheme or "").lower()
    if scheme not in ("http", "https") or not hostname or p.username is not None or p.password is not None:
        return None
    host_for_url = "[" + hostname + "]" if ":" in hostname else hostname
    return scheme + "://" + host_for_url + ((":" + str(port)) if port else "")


def _make_origin_ok(req, public_origins: set):
    def _origin_ok() -> bool:
        """unsafe 登录等请求必须同源：Origin 优先，缺失用 Referer，都没有→拒绝。

        public_origins 非空时按完整 scheme+host+port 精确匹配；否则与
        request.scheme + request.host（含端口）比较。
        """
        src = req.headers.get("Origin")
        if src is None:
            src = req.headers.get("Referer")
        if src is None:
            return False
        origin = _normalized_origin(src)
        if origin is None:
            return False
        if public_origins:
            return origin in public_origins
        try:
            req_hostport = urlsplit("//" + (req.host or ""))
            req_host = (req_hostport.hostname or "").lower()
            req_port = req_hostport.port
        except Exception:  # noqa: BLE001
            return False
        req_scheme = (req.scheme or "").lower()
        if req_scheme not in ("http", "https") or not req_host:
            return False
        try:
            o = urlsplit(origin)
            o_port = o.port
        except Exception:  # noqa: BLE001
            return False
        default_port = 443 if o.scheme == "https" else 80
        req_default = 443 if req_scheme == "https" else 80
        return (
            o.scheme == req_scheme
            and (o.hostname or "").lower() == req_host
            and (o_port or default_port) == (req_port or req_default)
        )

    return _origin_ok


def _read_json_body(req, max_bytes: int = 16384):
    """有界读取 JSON 请求体，返回 (dict, error_response_or_None)。"""
    try:
        raw = req.stream.read(max_bytes + 1) or b""
    except Exception:  # noqa: BLE001
        raw = b""
    if len(raw) > max_bytes:
        return None, ({"ok": False, "error": "请求体过大", "error_code": "account_request_too_large"}, 413)
    try:
        parsed = json.loads(raw.decode("utf-8")) if raw else {}
    except Exception:  # noqa: BLE001
        parsed = {}
    if not isinstance(parsed, dict):
        parsed = {}
    return parsed, None


# ---------------------------------------------------------------------------
# Flask integration
# ---------------------------------------------------------------------------
def install_accounts_access(app, project_root, *, audit_sink=None) -> bool:
    """在 create_app 中调用；未设 SAFETY_ACCOUNTS_R906=1 时返回 False 且不注册任何东西。"""
    if not is_enabled():
        return False
    if app.extensions.get("accounts_r906"):
        return True
    # 与 r904 单密钥门禁互斥：同时启用会让路由/签名 cookie 互相覆盖，直接拒绝启动。
    if _env_flag("SAFETY_REMOTE_ACCESS") or app.config.get("REMOTE_ACCESS_ENABLED") \
            or "remote_login_submit" in app.view_functions or "remote_login_page" in app.view_functions:
        raise AccountsConfigError(
            "SAFETY_ACCOUNTS_R906 与 r904 单密钥门禁不兼容，不能同时启用；"
            "请设 SAFETY_REMOTE_ACCESS=0（或移除）仅启用多账号，并让控制器走 accounts 模式。"
        )
    if any(n in app.view_functions for n in (
        "accounts_r906_login_submit", "accounts_r906_login_page", "accounts_r906_status",
    )):
        raise AccountsConfigError("accounts_r906 路由已被其他模块注册，拒绝重复安装")

    from flask import (Response, g, jsonify, make_response, redirect, request, session)

    project_root = Path(project_root)
    db_path = get_db_path(project_root)
    store = AccountStore(db_path)
    store.initialize()
    idle_seconds = _env_seconds("SAFETY_ACCOUNTS_IDLE_SECONDS", DEFAULT_IDLE_SECONDS)
    absolute_seconds = _env_seconds("SAFETY_ACCOUNTS_ABSOLUTE_SECONDS", DEFAULT_ABSOLUTE_SECONDS)
    secure_cookie = (os.getenv("SAFETY_ACCOUNTS_COOKIE_SECURE", "1").strip().lower()
                     not in ("0", "false", "no", "off"))
    login_delay = _env_login_delay()
    public_origins = {
        _normalized_origin(o) for o in (os.getenv("SAFETY_REMOTE_PUBLIC_ORIGIN") or "").split(",")
        if str(o).strip()
    }
    public_origins.discard(None)
    limiter = LoginRateLimiter()
    origin_ok = _make_origin_ok(request, public_origins)
    # 首次设置只接受与当前本机 Host 严格同源的 Origin（不套用公网隧道 origin 列表）。
    local_origin_ok = _make_origin_ok(request, set())
    cookie_name = COOKIE_NAME_SECURE if secure_cookie else COOKIE_NAME_INSECURE

    app.config.update({
        "SECRET_KEY": store.get_session_secret(),
        "SESSION_COOKIE_NAME": cookie_name,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SECURE": bool(secure_cookie),
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_PATH": "/",
        "SESSION_COOKIE_DOMAIN": None,
        "SESSION_REFRESH_EACH_REQUEST": False,
        "PERMANENT_SESSION_LIFETIME": timedelta(seconds=absolute_seconds),
        "ACCOUNTS_R906_ENABLED": True,
        "ACCOUNTS_R906_IDLE_SECONDS": idle_seconds,
        "ACCOUNTS_R906_ABSOLUTE_SECONDS": absolute_seconds,
        "ACCOUNTS_R906_SECURE_COOKIE": bool(secure_cookie),
        "ACCOUNTS_R906_DB": str(db_path),
    })
    app.extensions["accounts_r906"] = {
        "store": store,
        "db_path": str(db_path),
        "idle_seconds": idle_seconds,
        "absolute_seconds": absolute_seconds,
        "secure_cookie": bool(secure_cookie),
        "cookie_name": cookie_name,
        "limiter": limiter,
    }
    if audit_sink is not None:
        register_audit_sink(audit_sink)

    # -- tiny helpers -------------------------------------------------------
    def _err(message, code, status, **extra):
        payload = {"ok": False, "error": message, "error_code": code}
        payload.update(extra)
        return jsonify(payload), status

    def _unauth_json():
        return _err("请先登录 LabScope", "account_auth_required", 401, login_url="/login")

    def _admin_guard():
        user = getattr(g, "user", None)
        if not user or user.get("role") not in MANAGER_ROLES:
            return _err("需要管理员或 OP（群主）权限", "account_admin_required", 403)
        return None

    def _permission_denied(exc):
        return _err(str(exc) or "权限不足", "account_permission_denied", 403)

    def _body_or_413():
        body, err = _read_json_body(request)
        if err is not None:
            payload, code = err
            return None, (jsonify(payload), code)
        return body, None

    # -- gate ---------------------------------------------------------------
    @app.before_request
    def accounts_r906_guard():
        g.user = None
        g.csrf_token = None
        g.account_session = None
        try:
            sid = session.get("accounts_sid")
        except Exception:  # noqa: BLE001 - 签名坏 cookie 视作未登录
            sid = None
        if isinstance(sid, str) and sid:
            sess = store.get_session(sid, idle_seconds=idle_seconds)
            if sess is None:
                try:
                    session.clear()
                except Exception:  # noqa: BLE001
                    pass
            else:
                g.user = sess["user"]
                g.csrf_token = sess["csrf_token"]
                g.account_session = sess
        path = request.path or "/"
        if path in _PUBLIC_PATHS:
            return None
        if getattr(g, "user", None) is None:
            if path.startswith("/api/"):
                return _unauth_json()
            if request.method in ("GET", "HEAD"):
                nxt = path
                if request.query_string:
                    nxt += "?" + request.query_string.decode("utf-8", "ignore")
                return redirect("/login?" + urlencode({"next": _safe_next(nxt)}), code=302)
            return redirect("/login", code=302)
        # 配置类写操作只允许 OP（群主）；admin 与 member 一律 403 JSON。
        if is_owner_only_write(request.method, path) and g.user.get("role") != ROLE_OWNER:
            return _err("权限不足：此配置仅 OP（群主）可修改",
                        "account_owner_required", 403)
        # 初次/重置密码后强制改密：除状态、退出、改密外，其它 API 一律 403。
        # （页面/静态资源放行，让前端能加载改密表单；业务 API 全部被拦。）
        if (g.user.get("must_change_password") and path.startswith("/api/")
                and path not in _MUST_CHANGE_ALLOWED):
            return _err("首次登录或密码重置后必须先修改密码", "account_password_change_required",
                        403, change_password_url="/api/auth/change_password")
        if request.method not in _HTTP_UNSAFE_EXEMPT:
            supplied = request.headers.get("X-CSRF-Token") or ""
            expected = getattr(g, "csrf_token", None) or ""
            if not supplied or not expected or not hmac.compare_digest(
                    supplied.encode("utf-8"), expected.encode("utf-8")):
                return _err("跨站请求校验失败（CSRF）", "account_csrf_invalid", 403)
        return None

    @app.after_request
    def accounts_r906_after(resp):
        try:
            resp.headers.setdefault("X-Content-Type-Options", "nosniff")
            resp.headers.setdefault("X-Frame-Options", "DENY")
            resp.headers.setdefault("Referrer-Policy", "same-origin")
            resp.headers.setdefault("X-Robots-Tag", "noindex, nofollow, noarchive")
            if secure_cookie:
                resp.headers.setdefault("Strict-Transport-Security", "max-age=86400")
            if request.path not in ("/robots.txt", "/favicon.ico"):
                resp.headers["Cache-Control"] = "no-store"
            sess = getattr(g, "account_session", None)
            if isinstance(sess, dict) and sess.get("csrf_token"):
                resp.set_cookie(
                    CSRF_COOKIE_NAME, str(sess["csrf_token"]), max_age=None, path="/",
                    secure=bool(secure_cookie), httponly=False, samesite="Lax",
                )
            elif request.cookies.get(CSRF_COOKIE_NAME):
                resp.delete_cookie(CSRF_COOKIE_NAME, path="/", secure=bool(secure_cookie),
                                   samesite="Lax")
        except Exception:  # noqa: BLE001 - 响应头/cookie 小问题不能 500
            pass
        return resp

    # -- public pages -------------------------------------------------------
    @app.get("/robots.txt")
    def accounts_r906_robots():
        return Response("User-agent: *\nDisallow: /\n", mimetype="text/plain")

    @app.get("/favicon.ico")
    def accounts_r906_favicon():
        return Response(status=204)

    @app.get("/login")
    def accounts_r906_login_page():
        from account_templates_r906 import render_login_page

        next_path = _safe_next(request.args.get("next") or "/")
        if getattr(g, "user", None):
            return redirect(next_path, code=302)
        try:
            has_users = store.count_users() > 0
        except Exception:  # noqa: BLE001
            has_users = True
        if not has_users and _is_local_setup_request(request):
            from account_templates_r906 import render_setup_page
            resp = make_response(render_setup_page())
        else:
            resp = make_response(render_login_page(next_path, has_users=has_users))
        resp.headers["Content-Type"] = "text/html; charset=utf-8"
        return resp

    # -- auth API -----------------------------------------------------------
    @app.post("/api/auth/setup")
    def accounts_r906_setup_submit():
        """空库首次使用向导：仅本机直连 + 严格同源 Origin，可创建唯一 owner 并自动登录。"""
        if not _is_local_setup_request(request):
            return _err("首次设置只允许在 LabScope 所在的本机进行",
                        "account_setup_local_only", 403)
        if not local_origin_ok():
            return _err("跨站首次设置请求已拒绝", "account_cross_origin_blocked", 403)
        try:
            already = store.count_users() > 0
        except Exception:  # noqa: BLE001 - 库不可读时不能放开首次设置
            already = True
        if already:
            return _err("首次设置已经完成，请登录", "account_setup_already_done", 409)
        body, early = _body_or_413()
        if early is not None:
            return early
        password = body.get("password")
        if "confirm_password" in body and body.get("confirm_password") != password:
            return _err("两次输入的密码不一致", "account_password_mismatch", 400)
        try:
            owner = store.create_first_admin(
                body.get("username"), password,
                display_name=body.get("display_name"),
            )
        except SetupAlreadyDoneError:  # 并发第二个请求（BEGIN IMMEDIATE 内 count 检查）
            return _err("首次设置已经完成，请登录", "account_setup_already_done", 409)
        except PasswordTooWeakError as exc:
            return _err(str(exc), exc.code, 400)
        except AccountValidationError as exc:
            return _err(str(exc), exc.code, 400)
        made = store.create_session(owner["id"], idle_seconds=idle_seconds,
                                    absolute_seconds=absolute_seconds)
        session.clear()
        session["accounts_sid"] = made["sid"]
        session.permanent = True
        session.modified = True
        g.user = owner
        g.csrf_token = made["csrf_token"]
        g.account_session = {
            "user": owner, "csrf_token": made["csrf_token"], "sid_hash": made["sid_hash"],
            "expires_in_seconds": made["expires_in_seconds"],
            "expires_at": made["absolute_expires_at"],
        }
        _emit_audit("account_setup", actor=owner, target=owner,
                    summary="首次设置创建 OP（群主）账号 %s" % owner["username"],
                    status="success", ip=_client_ip(request))
        return jsonify({"ok": True, "user": owner, "next": "/"})

    @app.post("/api/auth/login")
    def accounts_r906_login_submit():
        if not origin_ok():
            return _err("跨站登录请求已拒绝", "account_cross_origin_blocked", 403)
        body, early = _body_or_413()
        if early is not None:
            return early
        username = body.get("username") if isinstance(body.get("username"), str) else ""
        password = body.get("password") if isinstance(body.get("password"), str) else ""
        next_path = _safe_next(body.get("next"))
        norm = username.strip().casefold()[:128]
        ip = _client_ip(request)
        allowed, retry_after = limiter.acquire(ip, norm)
        if not allowed:
            _emit_audit("login_failed", actor=None, target=None,
                        summary="登录失败：尝试次数过多", status="failure", ip=ip,
                        username=username[:128], reason="rate_limited")
            resp = jsonify({
                "ok": False,
                "error": "尝试次数过多，请稍后再试。",
                "error_code": "account_too_many_attempts",
                "retry_after_seconds": int(retry_after),
            })
            resp.headers["Retry-After"] = str(int(max(1, retry_after)))
            return resp, 429
        user = store.authenticate(username, password)
        if user is None:
            limiter.failed(ip, norm)
            _emit_audit("login_failed", actor=None, target=None,
                        summary="登录失败：用户名或密码错误", status="failure", ip=ip,
                        username=username[:128], reason="invalid_credentials")
            if login_delay > 0:
                time.sleep(login_delay)
            return _err("用户名或密码错误", "account_invalid_credentials", 401)
        # 成功：先撤销已有会话（防会话固定）。撤销失败必须中止，绝不签发新会话、
        # 也不清掉旧会话 cookie（旧会话仍然有效）。
        old_sess = getattr(g, "account_session", None)
        if isinstance(old_sess, dict) and old_sess.get("sid_hash"):
            try:
                revoked_old = store.revoke_session_hash(old_sess["sid_hash"])
            except Exception:  # noqa: BLE001
                revoked_old = False
            if not revoked_old:
                _emit_audit("login_failed", actor=None, target=None,
                            summary="登录失败：旧会话撤销失败", status="failure", ip=ip,
                            username=username[:128], reason="revoke_failed")
                return _err("登录失败：旧会话撤销失败，请稍后重试",
                            "account_revoke_failed", 503)
        limiter.succeeded(ip, norm)
        session.clear()
        made = store.create_session(user["id"], idle_seconds=idle_seconds,
                                    absolute_seconds=absolute_seconds)
        session["accounts_sid"] = made["sid"]
        session.permanent = True
        session.modified = True
        g.user = user
        g.csrf_token = made["csrf_token"]
        g.account_session = {
            "user": user, "csrf_token": made["csrf_token"], "sid_hash": made["sid_hash"],
            "expires_in_seconds": made["expires_in_seconds"],
            "expires_at": made["absolute_expires_at"],
        }
        _emit_audit("login_success", actor=user, target=user,
                    summary="用户 %s 登录成功" % user["display_name"], status="success", ip=ip)
        return jsonify({"ok": True, "next": next_path})

    @app.post("/api/auth/logout")
    def accounts_r906_logout():
        user = getattr(g, "user", None) or {}
        sess = getattr(g, "account_session", None) or {}
        sid_hash = str(sess.get("sid_hash") or "")
        revoked = False
        if sid_hash:
            try:
                revoked = bool(store.revoke_session_hash(sid_hash))
            except Exception:  # noqa: BLE001
                revoked = False
        if not revoked:
            # 撤销没成功：保留 cookie 与服务器会话，不宣称已退出。
            _emit_audit("logout", actor=user or None, target=user or None,
                        summary="退出登录失败：会话撤销失败", status="failure",
                        ip=_client_ip(request), reason="revoke_failed", revoked=False)
            return _err("退出登录失败，请稍后重试", "account_revoke_failed", 503)
        session.clear()
        session.modified = True
        g.account_session = None
        g.csrf_token = None
        _emit_audit("logout", actor=user or None, target=user or None,
                    summary="用户 %s 退出登录" % user.get("display_name", ""),
                    status="success", ip=_client_ip(request), revoked=bool(revoked))
        return jsonify({"ok": True})

    @app.get("/api/auth/status")
    def accounts_r906_status():
        user = getattr(g, "user", None)
        if not user:
            payload = {"ok": True, "enabled": True, "authenticated": False}
            try:
                if store.count_users() == 0:
                    payload["needs_setup"] = True
            except Exception:  # noqa: BLE001
                pass
            return jsonify(payload)
        sess = getattr(g, "account_session", None) or {}
        return jsonify({
            "ok": True,
            "enabled": True,
            "authenticated": True,
            "user": user,
            "csrf_token": sess.get("csrf_token"),
            "expires_in_seconds": int(sess.get("expires_in_seconds") or 0),
            "idle_seconds": int(idle_seconds),
            "absolute_seconds": int(absolute_seconds),
        })

    @app.post("/api/auth/change_password")
    def accounts_r906_change_password():
        body, early = _body_or_413()
        if early is not None:
            return early
        user = getattr(g, "user", None)
        if not user:
            return _unauth_json()
        current = body.get("current_password")
        new = body.get("new_password")
        try:
            validate_password(new)
        except PasswordTooWeakError as exc:
            return _err(str(exc), exc.code, 400)
        if not isinstance(current, str):
            return _err("请求格式不正确", "account_invalid_request", 400)
        ip = _client_ip(request)
        norm = str(user["username"]).casefold()
        allowed, retry_after = limiter.acquire(ip, norm)
        if not allowed:
            resp = jsonify({
                "ok": False, "error": "尝试次数过多，请稍后再试。",
                "error_code": "account_too_many_attempts",
                "retry_after_seconds": int(retry_after),
            })
            resp.headers["Retry-After"] = str(int(max(1, retry_after)))
            return resp, 429
        try:
            updated_user = store.change_password(user["id"], current, new)
        except InvalidCredentialsError:
            limiter.failed(ip, norm)
            return _err("当前密码不正确", "account_current_password_invalid", 400)
        except PasswordTooWeakError as exc:
            limiter.succeeded(ip, norm)
            return _err(str(exc), exc.code, 400)
        limiter.succeeded(ip, norm)
        # 所有旧会话（含其它设备）已在 store.change_password 内立即撤销。
        # 为当前端续一个新会话（新 sid + 新 CSRF，使用 bump 后的 session_version），
        # 当前端无需重新登录；旧 cookie 中的旧 sid 已失效。
        renewed = store.create_session(user["id"], idle_seconds=idle_seconds,
                                       absolute_seconds=absolute_seconds)
        session.clear()
        session["accounts_sid"] = renewed["sid"]
        session.permanent = True
        session.modified = True
        g.user = updated_user
        g.csrf_token = renewed["csrf_token"]
        g.account_session = {
            "user": updated_user, "csrf_token": renewed["csrf_token"],
            "sid_hash": renewed["sid_hash"],
            "expires_in_seconds": renewed["expires_in_seconds"],
            "expires_at": renewed["absolute_expires_at"],
        }
        _emit_audit("account_password_changed", actor=user, target=user,
                    summary="用户 %s 修改了自己的密码" % user.get("display_name", ""),
                    status="success", ip=ip)
        return jsonify({
            "ok": True, "authenticated": True, "reauth_required": False,
            "csrf_token": renewed["csrf_token"], "user": updated_user,
        })

    # -- roster (any authenticated account, read-only) ----------------------
    @app.get("/members")
    def accounts_r906_members_page():
        from account_admin_templates_r906 import render_members_page

        user = get_authenticated_user()
        if not user:
            return redirect("/login?" + urlencode({"next": "/members"}), code=302)
        resp = make_response(render_members_page(user, store.list_roster()))
        resp.headers["Content-Type"] = "text/html; charset=utf-8"
        return resp

    @app.get("/api/lab_members")
    @app.get("/api/accounts/roster")
    def accounts_r906_lab_members():
        """实验室成员名单：登录即可读（含 member），仅安全字段。"""
        return jsonify({"ok": True, "members": store.list_roster()})

    # -- admin account API --------------------------------------------------
    @app.get("/accounts")
    def accounts_r906_accounts_page():
        from account_admin_templates_r906 import (
            render_accounts_forbidden_page,
            render_accounts_page,
        )

        user = get_authenticated_user()
        if not user:
            return redirect("/login?" + urlencode({"next": "/accounts"}), code=302)
        if user.get("role") not in MANAGER_ROLES:
            resp = make_response(render_accounts_forbidden_page(user), 403)
        else:
            resp = make_response(render_accounts_page(user))
        resp.headers["Content-Type"] = "text/html; charset=utf-8"
        return resp

    @app.get("/api/accounts")
    def accounts_r906_accounts_list():
        denied = _admin_guard()
        if denied is not None:
            return denied
        accounts = store.list_users()
        # admin 只看到自己可管理的普通成员；owner 看到全部账号。
        if g.user.get("role") == ROLE_ADMIN:
            accounts = [a for a in accounts if a.get("role") == ROLE_MEMBER]
        return jsonify({"ok": True, "accounts": accounts})

    @app.post("/api/accounts")
    def accounts_r906_accounts_create():
        denied = _admin_guard()
        if denied is not None:
            return denied
        body, early = _body_or_413()
        if early is not None:
            return early
        try:
            if "role" in body and g.user.get("role") != ROLE_OWNER:
                return _err("权限不足：管理员只能新增普通成员，不能设置账号角色",
                            "account_permission_denied", 403)
            created = store.create_user(
                body.get("username"), body.get("password"),
                display_name=body.get("display_name"),
                role=body.get("role") if body.get("role") is not None else "member",
                must_change_password=body.get("must_change_password", False),
                actor_id=g.user["id"],
            )
        except AccountPermissionError as exc:
            return _permission_denied(exc)
        except DuplicateUsernameError:
            return _err("用户名已存在", "account_username_taken", 409)
        except PasswordTooWeakError as exc:
            return _err(str(exc), exc.code, 400)
        except AccountValidationError as exc:
            return _err(str(exc), exc.code, 400)
        _emit_audit("account_created", actor=getattr(g, "user", None), target=created,
                    summary="创建账号 %s（%s）" % (created["username"],
                                                 ROLE_LABELS.get(created["role"], created["role"])),
                    status="success", ip=_client_ip(request))
        return jsonify({"ok": True, "user": created}), 201

    @app.patch("/api/accounts/<int:user_id>")
    def accounts_r906_accounts_patch(user_id: int):
        denied = _admin_guard()
        if denied is not None:
            return denied
        body, early = _body_or_413()
        if early is not None:
            return early
        if "role" in body and g.user.get("role") != ROLE_OWNER:
            return _err("权限不足：管理员不能修改账号角色",
                        "account_permission_denied", 403)
        updates = {}
        try:
            if "enabled" in body:
                updates["enabled"] = _clean_enabled(body.get("enabled"))
            if "role" in body:
                updates["role"] = _clean_role(body.get("role"))
            if "display_name" in body:
                updates["display_name"] = _clean_display_name(body.get("display_name"), "")
        except AccountValidationError as exc:
            return _err(str(exc), exc.code, 400)
        if not updates:
            return _err("没有可更新的字段（enabled/role/display_name）", "account_invalid_request", 400)
        before = store.get_user(user_id)
        if before is None:
            return _err("账号不存在", "account_not_found", 404)
        try:
            after = store.update_user(user_id, actor_id=g.user["id"], **updates)
        except AccountNotFoundError:
            return _err("账号不存在", "account_not_found", 404)
        except AccountPermissionError as exc:
            return _permission_denied(exc)
        except SelfActionForbiddenError as exc:
            return _err(str(exc), "account_self_forbidden", 403)
        except LastOwnerError as exc:
            return _err(str(exc), "account_last_owner", 409)
        except AccountValidationError as exc:
            return _err(str(exc), exc.code, 400)
        changes = {}
        for field in ("enabled", "role", "display_name"):
            if before.get(field) != after.get(field):
                changes[field] = {"before": before.get(field), "after": after.get(field)}
        parts = []
        if "enabled" in changes:
            parts.append("启用账号" if after["enabled"] else "禁用账号")
        if "role" in changes:
            parts.append("角色改为%s" % ROLE_LABELS.get(after["role"], after["role"]))
        if "display_name" in changes:
            parts.append("显示名改为 %s" % after["display_name"])
        _emit_audit("account_updated", actor=getattr(g, "user", None), target=after,
                    summary="修改账号 %s：%s" % (after["username"], "、".join(parts) or "更新"),
                    status="success", ip=_client_ip(request), changes=changes)
        return jsonify({"ok": True, "user": after})

    @app.post("/api/accounts/<int:user_id>/reset_password")
    def accounts_r906_accounts_reset_password(user_id: int):
        denied = _admin_guard()
        if denied is not None:
            return denied
        body, early = _body_or_413()
        if early is not None:
            return early
        existed = store.get_user(user_id)
        if existed is None:
            return _err("账号不存在", "account_not_found", 404)
        try:
            updated = store.reset_password(
                user_id, body.get("password"), actor_id=g.user["id"],
                must_change_password=body.get("must_change_password", False),
            )
        except AccountNotFoundError:
            return _err("账号不存在", "account_not_found", 404)
        except AccountPermissionError as exc:
            return _permission_denied(exc)
        except PasswordTooWeakError as exc:
            return _err(str(exc), exc.code, 400)
        except AccountValidationError as exc:
            return _err(str(exc), exc.code, 400)
        _emit_audit("account_password_reset", actor=getattr(g, "user", None), target=updated,
                    summary="重置账号 %s 的密码" % updated["username"], status="success",
                    ip=_client_ip(request))
        return jsonify({"ok": True})

    @app.post("/api/accounts/<int:user_id>/force_logout")
    def accounts_r906_accounts_force_logout(user_id: int):
        denied = _admin_guard()
        if denied is not None:
            return denied
        target = store.get_user(user_id)
        if target is None:
            return _err("账号不存在", "account_not_found", 404)
        try:
            count = store.force_logout(user_id, actor_id=g.user["id"])
        except AccountNotFoundError:
            return _err("账号不存在", "account_not_found", 404)
        except AccountPermissionError as exc:
            return _permission_denied(exc)
        except SelfActionForbiddenError as exc:
            return _err(str(exc), "account_self_forbidden", 403)
        _emit_audit("account_force_logout", actor=getattr(g, "user", None), target=target,
                    summary="强制下线账号 %s（%d 个会话）" % (target["username"], count),
                    status="success", ip=_client_ip(request), session_count=count)
        return jsonify({"ok": True, "session_count": count})

    return True


# ---------------------------------------------------------------------------
# Public helpers for other modules (lead wiring)
# ---------------------------------------------------------------------------
def get_authenticated_user():
    """返回当前请求的 flask.g.user（公开字段 dict），没有则 None。"""
    try:
        from flask import g, has_request_context
        if not has_request_context():
            return None
        user = getattr(g, "user", None)
        return dict(user) if isinstance(user, dict) else None
    except Exception:  # noqa: BLE001
        return None


def get_csrf_token():
    """返回当前会话的 CSRF token（给写路由/模板用）；未登录返回 None。"""
    try:
        from flask import g, has_request_context
        if not has_request_context():
            return None
        val = getattr(g, "csrf_token", None)
        return str(val) if val else None
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------------------
# First owner (local-only CLI / trusted Python; never an unauthenticated HTTP route)
# ---------------------------------------------------------------------------
def init_admin(project_root, username: str, password: str, display_name: str = "管理员") -> dict:
    store = AccountStore(get_db_path(project_root))
    store.initialize()
    return store.create_first_admin(username, password, display_name=display_name)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="LabScope r906 账号库本机初始化")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init-admin", help="在空账号库创建首个启用的 OP（群主）（仅本机 CLI）")
    p.add_argument("--root", default=os.getcwd(), help="LabScope 项目根目录")
    p.add_argument("--username", required=True)
    p.add_argument("--display-name", default="管理员")
    args = parser.parse_args(argv)
    if args.cmd == "init-admin":
        first = getpass.getpass("OP（群主）密码（至少 12 位，不回显）: ")
        second = getpass.getpass("再次输入密码: ")
        if first != second:
            print("两次输入不一致，未创建账号。", file=sys.stderr)
            return 2
        try:
            user = init_admin(Path(args.root), args.username, first, args.display_name)
        except Exception as exc:  # noqa: BLE001
            print("初始化失败：%s" % exc, file=sys.stderr)
            return 1
        print("已创建首个 OP（群主）：%s（id=%d）。" % (user["username"], user["id"]))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
