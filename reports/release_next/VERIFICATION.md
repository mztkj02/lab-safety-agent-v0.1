# 增量候选包验证结果

- 验证命令：`.\.venv\Scripts\python.exe reports\release_next\verify_release.py`
- 冻结代码基线：`b0ac93970e8b19618ba842db98e3221e6563490a`
- 打包时仓库 HEAD：`98d0807218deb56f635353c9d9c8142f2bf3c1fb`（相对冻结基线仅文档增量）
- 打包时工作树：`dirty=true`；349 个 tracked status entries、597 个 untracked status entries、37080 个 untracked files。
- 验证退出码：**0**
- `package_verification`：**PASS**
- `source_binding`：**PASS**
- 失败项：**0**

## 验证数字

| 项目 | 结果 |
|---|---:|
| manifest release files | 26 |
| evidence snapshots | 17 |
| incremental changed files | 15 |
| SHA256 entries checked（含本文件） | 28 |
| semantic checks | 11 / 11 |
| 增量补丁 SHA256 | `4e2a12fb14531f8205793137b4a43bae061d634446ed019e670d8c1ea7c542ae` |

验证器逐字节重算 `6e26ab2..b0ac939` 的 `app/src/ui/tests` Git binary diff，并与交付补丁比较；不要求运行时 HEAD 停住。`verification_result.json` 是最终运行原始输出。

## 回归与风险裁决

- 本次默认关闭两个可选开关，实测全量回归：**874 passed / 2 skipped / 2 xfailed / 3 warnings in 36.52s**。
- 2 项 skip 是 Windows symlink 权限（WinError 1314）边界，仍需有权限环境复验。
- blind_v1：**FAIL**，19 张、8 FN、漏报 42.11%；本次未重跑。
- blind_v2：**pending / pending_permission / freeze=false / 非金标**。
- 整体：**NO-GO / overall_acceptance_passed=false**。

**PASS 仅表示包内文件、证据快照、验收语义和冻结源码绑定校验通过，不表示真实风险验收通过。**
