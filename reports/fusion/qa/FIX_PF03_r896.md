# FIX_PF03_r896 — Windows DACL + .bak 不保存明文 Key（PF-03 可修边界）

- 日期：2026-12-22（Asia/Shanghai）
- 执行：audit-profiles
- 授权范围：只改 `src/model_profiles_r888.py` + `tests`；未改 `app/server.py` / `ui/index.html` / 其它 src；未 commit、未重启、未删数据、未打印真实 Key（测试只用假 Key）。
- 保留的用户设计：**主文件 `configs/llm_profiles.json` 仍是明文（不做 DPAPI / 凭证库 / 改变显示）**；旧 `llm_config.json` 原样保留。只修「Windows ACL」「`.bak` 不落明文」「已有旧文件的兼容修补」。
- 结论：PF-03 的安全边界已修；新增 PF-03 回归 6 条全过；相关 8 文件 **140 passed in 56.23s**；原始输出 `reports/fusion/qa/fix_pf03_r896_pytest.txt`。

## 1. Windows DACL 收紧

文件：`src/model_profiles_r888.py`

- 新增 `_current_windows_user_sid()`（L546，`whoami /user /fo csv /nh` 解析当前 SID；`lru_cache` 缓存；`CREATE_NO_WINDOW` 不弹控制台）。失败时退回 `USERDOMAIN\USERNAME`；两者都拿不到则**写盘直接抛 `OSError`**，不会“先按不安全方式写下去”。
- 新增 `_harden_windows_acl(path)`（L565）：调用
  `icacls <file> /inheritance:r /grant:r *<当前用户SID>:(F) *S-1-5-18:(F) *S-1-5-32-544:(F)`
  ——去继承，仅当前用户 + SYSTEM + Administrators Full control（SID 用 `*`，不依赖本机账户/组显示语言）。icacls 返回非 0 抛 `OSError`。
- 新增 `_restrict_file_access(path, 0o600)`（L591）：Windows 走 icacls；POSIX 仍 `os.chmod`（原行为）。
- `_atomic_write_text`（L602）：`mkstemp` 后**在写入内容之前**先收紧临时文件的 ACL（L607 附近），再写/flush/fsync/`os.replace`；替换后再收紧目标。避免“临时文件先写入明文 Key，再 chmod（Windows 无效）”的竞态窗口。
- `save_profiles`（L650）写到主文件、`.bak` 都走这套 `_atomic_write_text`；即使 `backup=False`，也会再对已存在的 `.bak` 调 `_restrict_file_access`。
- 兼容旧文件：新增 `_repair_existing_security_once(target)`（L688），`load_profiles`（L849）首次读取每个 store 路径时（每进程一次）对**已存在的主文件与旧 `.bak`** 补做 icacls 去继承，并清理旧 `.bak` 的明文 Key。这样升级部署后不必等下一次保存：旧主文件（之前 `chmod 600` 实际没设 DACL）和旧 `.bak` 在首次加载就被收紧。
- 读时修补失败（例如只读文件、icacls 被拒）只记 `profile_acl_repair_failed` warning，不阻塞读取；写路径失败则抛错、不落 insecure 文件。

### 真实 Windows 验证（临时目录，未碰真实 `configs`）

`D:\XHHinfo\tmp\pf03_acl_verify_r896.log` 的核心输出（当前用户 `MAKISE\25486`）：

```
backup_has_demo_key = False
ACL llm_profiles.json
    BUILTIN\Administrators:(F)
    NT AUTHORITY\SYSTEM:(F)
    MAKISE\25486:(F)
ACL llm_profiles.json.bak
    BUILTIN\Administrators:(F)
    NT AUTHORITY\SYSTEM:(F)
    MAKISE\25486:(F)
```

无任何 `(I)` 继承 ACE，无 `Users:(RX)` / `Authenticated Users:(M)`；文件仍能被当前用户读取、后续保存仍可写（见测试）。主文件仍然是明文 Key（用户接受的设计）。

## 2. `.bak` 不再保存明文 Key

文件：`src/model_profiles_r888.py`

- `_backup_text_for`（L623）：不管 `redact_ids` 是哪些 id，都**清空所有 profiles 的 `api_key`**（改成空串 `""`，不是掩码字符串，避免加载备份时把掩码当 Key）。旧文本不是可识别的档案 JSON（解析失败、顶层不是对象、`profiles` 不是 list）时返回 `None`——不会把不可解析的旧文件原样复制为备份。
- `_scrub_existing_backup`（L637）：清理已存在的 `.bak`（合法档案 JSON 的 Key 全清）。它现在在 `save_profiles` 每次保存后都会尝试（含 `backup=False`、`old_text is None` 的路径；此前只在 `redact_ids` 非空时）。
- `save_profiles`：不再写带任何 Key 的备份；正常写前备份之后，若旧 `.bak` 仍在也继续清一次，并收紧其 ACL。
- `redact_ids` 参数保留仅为旧调用兼容；实际效果与 id 无关（所有 Key 都不进 `.bak`）。
- 旧 `llm_config.json` 不删不改（用户数据红线）；主文件明文不变。

## 3. 测试

新增 `tests/test_profiles_pf03_r896.py`（188 行，6 个用例；全部临时目录/假 Key/无网络；ACL 用例 `skipif(os.name != "nt")`，当前 Windows 实跑）：

1. `test_backup_never_contains_plaintext_keys`：两次 `add_profile` 后 `.bak` 的 `profiles[]` 所有 `api_key` 为 `""`，不含 KEY_A/KEY_B；主文件仍保留真实假 Key。
2. `test_legacy_existing_backup_is_scrubbed_even_when_backup_not_rewritten`：先生成旧 `.bak`（合法 JSON + 明文 LEGACY_KEY），调 `save_profiles(..., backup=False)` 后 `.bak` 中的 Key 被清、主文件不受影响。
3. `test_invalid_legacy_main_is_not_copied_verbatim_into_backup`：损坏的旧主文件（内含 Key 文本）保存时，不会把 Key 原样写进 `.bak`。
4. `test_windows_dacl_restricted_on_main_and_backup_and_still_readable`：主文件与 `.bak` `icacls` 文本无 `(I)`、正好 3 个 `:(F)`、无 `Users` 类权限；随后 `get_profile` 读取、`update_profile` 写回都成功（不锁死自己），ACL 保持。
5. `test_windows_dacl_of_legacy_backup_is_tightened_on_next_save`：普通写重建一个带继承 ACL 的旧 `.bak`（断言 `(I)` 在），`save_profiles(..., backup=False)` 后 ACL 收紧、Key 被清。
6. `test_load_repairs_existing_main_acls_and_legacy_backup`：手工写出带继承 ACL 的旧主文件 + 旧 `.bak`（含明文 key），**只调 `load_profiles`**（不保存）后，主文件与 `.bak` 都去继承/仅三个 Full-control、旧 `.bak` Key 被清；主文件明文 Key 仍可读（设计不变）。

旧测试同步改动（行为有意变化，仅 2 处断言）：`tests/test_model_profiles_r888.py:335` 原来断言 `.bak` 有 KEY_A，现改为「不含」；`:703` 原来断言 `.bak` 的 api_key == KEY_A，现改为 `""`。GC/删除/轮换其余测试未动。

执行结果：

- 新增测试 **修前**：`5 failed in 0.46s`（前 5 条；第 6 条是补的读取时修补，加它时先 `1 failed`）→ **修后**：`6 passed in 3.57s`。
- 相关回归（8 文件：`test_model_profiles_r888.py`、`test_profiles_pf03_r896.py`、`test_profiles_security_r896.py`、`test_profiles_wiring_r893.py`、`test_model_gateway_r816.py`、`test_gateway_wiring_r825.py`、`test_usermodel_flow_r839.py`、`test_ui_wave2_r892.py`）→ **140 passed in 56.23s**（`EXITCODE=0`，原始输出 `fix_pf03_r896_pytest.txt`；输出里的 ffmpeg moov/timeout 是既有媒体夹具警告，与本次无关）。

## 4. 改动文件 / 快照

| 文件 | 变化 |
|---|---|
| `src/model_profiles_r888.py` | 1567 行（原 1537 + 增改）；SHA256 前缀 `857d65e1a6d8c96e`；仅此一个 src 文件 |
| `tests/test_profiles_pf03_r896.py` | 新增 188 行 6 用例；SHA256 前缀 `c3a8d1d70c848ed6` |
| `tests/test_model_profiles_r888.py` | 仅 2 处旧断言随新备份契约更新（L335 / L703）；SHA256 前缀 `e71b2669620af18a` |

关键函数修后行号：`_current_windows_user_sid` L546，`_harden_windows_acl` L565，`_restrict_file_access` L591，`_atomic_write_text` L602，`_backup_text_for` L623，`_scrub_existing_backup` L637，`save_profiles` L650，`_repair_existing_security_once` L688，`load_profiles` L849。

## 5. 已知残余 / 交接

1. **主文件明文**仍是用户接受的设计：`configs/llm_profiles.json` 不加密，也不改 UI 回显方式。本次只是使其 Windows ACL 真正限于当前用户/SYSTEM/Administrators（并修补已有旧文件的继承 ACL）。
2. **旧 `llm_config.json`** 保留原样（不删不改）；里面的明文 Key 属于用户指定的数据红线，仍是既有残余。旧 `.bak` 若内容是不可解析的 JSON：ACL 会收紧，但为遵守「不删旧数据/不破坏旧备份」不清其原文——若其有明文 Key，保留为已知残余（合法档案 JSON 的旧 `.bak` 会自动脱敏）。
3. 读时修补失败只 warning（不阻塞浏览）；写时 icacls 失败会报错而非落 insecure 文件。若以后把 config 放到不支持 ACL 的网络/FAT 盘，保存会失败；请换回本地 NTFS 或显式调整部署。
4. 本次未改 `app/server.py` / `ui/index.html` / `model_gateway.py`；PF-04 等其它审计项不在范围。无 commit/重启。

## 6. 2026-12-22 追加：p1-pf03-final（明文 Key 最终收口；取代 §5 第 1/2 条）

用户改口要求磁盘静态不明文保存 Key。现已用 Windows DPAPI（ctypes，当前用户范围）加密 `llm_profiles.json` 与旧 `llm_config.json` 的 `api_key`；旧明文首次读取自动迁移（profile `.bak` 与 `llm_config.json.bak` 的 api_key 均置空）；损坏/跨用户密文不崩、视为空 Key。新增 `src/secret_store_r896.py`，相应改 `src/model_profiles_r888.py`、`src/llm.py` + tests。§5 第 1 条“主文件明文仍接受”与第 2 条“旧 llm_config 不改”**不再适用于当前代码**。完整记录见 `FIX_PF03_FINAL_r896.md`；raw `fix_pf03_final_r896_pytest.txt`（277 passed）。仍未改 app/server/ui，未 commit。
