# FIX_PF03_FINAL_r896 — API Key 磁盘静态加密（Windows DPAPI + 旧明文迁移）

- 日期：2026-12-22（Asia/Shanghai）
- 执行：audit-profiles
- 接活：`p1-pf03-final`（用户改口：不再接受主文件/旧 llm_config 明文 Key，要求“能用的软件”）
- 范围：新增 `src/secret_store_r896.py`；改 `src/model_profiles_r888.py`、`src/llm.py` + tests。**未改 app/server.py、ui/index.html**；未 commit、未重启、未删数据、未打印真实 Key（只用假 Key）。
- 结果：**Windows DPAPI（ctypes，CurrentUser scope）已落地**；profile 主文件、旧 profile 明文、旧 llm_config 明文均自动迁移为密文；`.bak` 不保存明文 Key；损坏密文不崩且当空 Key。新增 15 条加密回归全过；14 文件相关回归 **277 passed in 46.99s**（EXITCODE=0，原始输出 `fix_pf03_final_r896_pytest.txt`）。

## 存储格式（`src/secret_store_r896.py`，164 行）

| 形式 | 说明 |
|---|---|
| `dpapi:v1:<urlsafe-base64>` | Windows `CryptProtectData` 当前用户范围；`CryptUnprotectData` 解回。跨 Windows 用户/机器不可解（预期）。 |
| `keyring:v1:<account>` | 非 Windows/DPAPI 不可用时的 OS keyring fallback（`import keyring` 可选依赖）。 |
| `env:v1:<VAR_NAME>` | 环境变量引用，只读模式；不把值写盘。 |
| 其它字符串 | 旧明文，读兼容并立即触发迁移。 |

- Windows 用 `ctypes.WinDLL("crypt32")` 的 `CryptProtectData/CryptUnprotectData`，`DATA_BLOB` + `LocalFree`；`CRYPTPROTECT_UI_FORBIDDEN=0x1`。无自写 XOR/自制加密。
- `looks_like_protected_secret()` 认 `dpapi:`/`keyring:`/`env:` **所有版本族**；未知版本/损坏 base64/DPAPI 解密失败 -> 抛 `SecretDecryptError`（消息不含密文或 Key）。
- 非 Windows 写盘：DPAPI 不可用时尝试 `keyring`；两者都没有 -> `SecretStoreUnavailable`，调用方拒绝把 Key 写为明文（不会静默降级）。`env:v1:<VAR>` 引用可直接用于有 env 值的环境。
- 不记日志/不回显 Key；`protect_secret` 对已经是 token 的值幂等（不二次加密）。

## 1) `model_profiles.json` — 写盘加密、读内存解密、旧明文自动迁移

`src/model_profiles_r888.py`：

- 新增：
  - `_decrypt_profile_api_key`（L562）：token -> 明文；损坏/跨用户 -> 空串 + `profile_api_key_unreadable` warning（**不把密文当 Key**）。
  - `_decrypt_store_for_memory`（L578）：读文件后逐 profile 解密；同时返回 `had_plaintext`。
  - `_encrypt_store_for_disk`（L599）：写盘前把非空明文 `api_key` 换成 `dpapi:v1:…`（per-profile account `profile:<id>`）；已是 token 则保留；无安全后端 -> `ProfileError`，拒绝写明文。
- `save_profiles` 改为写 `_dump_json(_encrypt_store_for_disk(normalized))`。`.bak` 仍由 `_backup_text_for` 清空所有 `api_key`（不含明文）。内存返回的 normalized 仍是明文（给 dispatcher/客户端内部用）。
- `_read_store_file`（L789）：解析 -> 解密 -> 校验；若发现旧明文 Key，`save_profiles(normalized, target, backup=True)` 自动回写密文（`.bak` 中 Key 为空）。失败只 warning，不阻塞读取。
- `_migrate_profile_from_config`：旧 llm_config 若已是 DPAPI token，用 `account="llm_config"` 解回；损坏 -> 空 Key，不崩。
- DPAPI 解密失败时 `public_view.has_key=False`、`usable=False`；`profiles_for` 仍可见档案（不丢配置），但不会用坏密文发请求。
- 旧的 PF-03 ACL/`.bak` 脱敏/读时修补逻辑保留不变（用户数据红线继续遵守）。

## 2) `llm_config.json` — 旧文件 Key 迁移（改 `src/llm.py`，未改 server/ui）

- `validate_llm_settings`（L69）：`api_key` 是保护 token 时用 `account="llm_config"` 解回；损坏/未知版本 warning 后视为空 Key；`********`/空仍按原“沿用 existing_key”语义。
- `_migrate_plaintext_llm_config_key`（L103）：首次读到旧明文 `api_key` 时：
  1) `protect_secret(..., account="llm_config")` 得 DPAPI token；
  2) 先写 `llm_config.json.bak`（**api_key 置空**，不含明文）；再 `_atomic_write_text` 写主文件（保留其它字段与 unknown fields）；
  3) 写失败只 warning，不冒泡；下次 load 再试。
- `load_llm_settings`（L133）：正常计算 settings 后，若原始 raw 有旧明文 Key，调用上面的迁移。返回给调用方的 settings 仍是明文（内存用）。
- **server 保存路径仍不改**：`/api/settings` 保存 handler 先用 `json.dumps(settings)` 写明文，随后自身调用 `_llm_settings()`（L1913）会走 `load_llm_settings` 把文件立刻加密/迁移；`test_gui.py::test_settings_roundtrip_masks_key` 实测保存后文件不含明文并可用 `load_llm_settings` 解回。**残余窗口**：handler 写盘到紧接着 load 加密之间是极短明文窗口；若进程在此间崩溃，文件仍是明文，但下次 `load_llm_settings` 仍会迁移。要彻底消除窗口需 server owner 改为直接调用安全写盘 helper（本轮禁改 server）。
- `_saved_llm_settings` 等通过 `validate_llm_settings` 读 token 已能解回；其他 server 调用 `load_llm_settings` 均正常。

## 3) 测试（先红→绿）

新增 `tests/test_profiles_key_encryption_r896.py`（201 行，15 用例；全部假 Key、temp dir、无网络；DPAPI 用例 `skipif(os.name != "nt")`）：

- secret_store: DPAPI 真加密往返（token 不含明文、能解回）；env 引用；损坏/未知 token（坏 base64、截断、`dpapi:v2:`、缺失 keyring/env）抛 `SecretDecryptError`。
- profile: `add_profile` 后盘上无明文、disk token；`load_profiles/get_profile` 解回；旧明文 profile 自动迁移并写 `.bak`（bak 无 Key）；损坏密文不崩、api_key=""、public_state 无密文；再次 load 仍解回。
- llm_config: 旧明文自动迁移、主/bak 不含 Key、下次 load 解回；损坏密文当空 Key；**已加密 llm_config 再迁入 profile** 得明文 Key；损坏 llm_config 迁入 profile 得空 Key。

实现前：测试收集 `ModuleNotFoundError: secret_store_r896`（红）。实现后：`15 passed in 0.93s`。
既有测试适配（行为有意变化）：
- `tests/test_gui.py`：`_write_llm_config` 现在写 DPAPI token；新增 `_disk_api_key` helper 解密断言；原“磁盘 api_key == 明文”的 5 处改为 `_disk_api_key(path)==…`；`test_settings_roundtrip_masks_key` 另断言盘上不等于明文。37 passed。
- `tests/test_model_profiles_r888.py`：2 处“盘上含明文/KEY_B in main”的断言改为“盘上是密文且 load 能解回 KEY_B”；1 处 backup 断言已是上一轮改的脱敏语义。
- `tests/test_ui_wave2_r892.py`：`profiles_file` 不再含 secret，改为解析磁盘 token 并确认不是明文（且 load 后 has_key 已由后文覆盖）。
- `tests/test_profiles_pf03_r896.py`：main 明文断言改明文不在盘上、disk api_key 是保护 token。

**相关回归**（最终代码，14 文件）：
`tests/test_profiles_key_encryption_r896.py`、`test_model_profiles_r888.py`、`test_profiles_pf03_r896.py`、`test_profiles_gateway_p2_r896.py`、`test_profiles_security_r896.py`、`test_profiles_wiring_r893.py`、`test_ui_wave2_r892.py`、`test_gui.py`、`test_llm_r896_fixes.py`、`test_anthropic_support_r873.py`、`test_wiring_mainpath_r884.py`、`test_model_gateway_r816.py`、`test_gateway_wiring_r825.py`、`test_usermodel_flow_r839.py`
→ **277 passed in 46.99s**（原始输出 `reports/fusion/qa/fix_pf03_final_r896_pytest.txt`）。

## 4) 文件 / 快照

| 文件 | 变化 |
|---|---|
| `src/secret_store_r896.py` | 新增 164 行；DPAPI/keyring/env token helper |
| `src/model_profiles_r888.py` | 1661 行；加密保存/解密读取/旧明文迁移；SHA256 前缀 `73a357a12ee91d88` |
| `src/llm.py` | 1258 行；validate 解密 token、load 自动迁移 llm_config；SHA256 前缀 `bf75c4cb5e9dc79a`（**唯一改动的现有 src 文件**；未改 server/ui） |
| `tests/test_profiles_key_encryption_r896.py` | 新增 201 行 15 用例 |
| `tests/test_gui.py` | 37 passed；helper 写密文 + 5 处盘上断言 |
| `tests/test_model_profiles_r888.py` | 盘上 Key 断言改为密文 |
| `tests/test_ui_wave2_r892.py` | profiles_file 断言改为密文 |
| `tests/test_profiles_pf03_r896.py` | main 加密断言 |

## 5) 已知残余 / 交接

1. **server 保存窗口**：本轮禁改 server；`/api/settings` 先写明文再由紧随的 `load_llm_settings()` 重写密文（已在 test_gui 验证最终态密文）。极端崩溃窗口仍可能留下明文；要彻底消除需 server owner 在 handler 内直接用 `secret_store.protect_secret`/加密写盘。下次 load 仍会迁移。
2. **DPAPI 作用域**：密文绑定当前 Windows 用户/机器（用户明确接受跨机不可解）。换机器/换用户时 token 解不开 -> 不会崩，档案 has_key=False，需重新填 Key。非 Windows 若有 keyring 用 keyring；无 keyring 写盘会拒绝明文（需 env 引用或安装 keyring）——本轮 Windows 实机已走 DPAPI 真路径。
3. **旧 `.bak`/旧明文残留**：合法旧 `.bak` 的 key 已被清；不可解析旧 `.bak` 只收 ACL 保留原文（上一轮已知，不删数据）。旧 `llm_config.json.bak` 由迁移写成 api_key 置空，不含明文。
4. 未 commit/未重启；未改 app/server.py / ui / model_dispatcher_r880.py。
