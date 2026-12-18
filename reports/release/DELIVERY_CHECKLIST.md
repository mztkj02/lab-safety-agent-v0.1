# 最终交付清单

- Release ID：`week1-20261218`
- 打包日期：2026-12-18
- 总判定：**NO-GO（整体安全验收未达标）**

## 1. 发布产物

| 检查 | 交付物 | 状态 |
|---|---|---|
| [x] | `README_RELEASE.md` | 已生成 |
| [x] | `RUN_COMMANDS.md` | 已生成 |
| [x] | `DEPENDENCIES.md` | 已生成 |
| [x] | `MODEL_WEIGHTS_SHA256.txt` | 已生成 |
| [x] | `requirements-resolved.txt` | 已生成 |
| [x] | `environment.json` | 已生成 |
| [x] | `ACCEPTANCE_SUMMARY.md` | 已生成，明确 blind_v1 FAIL |
| [x] | `SEVEN_DAY_SUMMARY.md` | 已生成，手机阅读简版 |
| [x] | `evidence/INDEX.md` | 已生成 |
| [x] | `evidence/manifest.json` | 已生成 |
| [x] | `ROLLBACK.md` | 已生成 |
| [x] | `GUI_AND_TEAM_CHAT.md` | 已生成 |
| [x] | 当前 GUI 截图 3 张 | 已保存 |
| [x] | 历史模拟模式截图 3 张 | 已保存并标注边界 |
| [x] | `release_manifest.json` | 已生成 |
| [x] | `SHA256SUMS.txt` | 已生成 |
| [x] | `verify_release.py` | 已生成 |
| [x] | `lab-safety-agent-week1-release-20261218.zip` | 已生成（文档/截图归档，不含代码与权重） |
| [x] | `lab-safety-agent-week1-release-20261218.zip.sha256` | 已生成 |
| [x] | `plugins/dsh-team-chat/` 自包含插件源码 | 已复制并逐文件核对 SHA256；待最终 freeze 后随归档重建 |
| [ ] | `source_changes.patch` | freeze 时由 manifest 脚本捕获 tracked diff |
| [ ] | `pip check` 结果 | 待主 venv 安装 httpx 后执行并记录 |
| [ ] | streaming smoke 结果 | 待 dev140/reagent 回归结束后执行 |

## 2. 验收状态

| 检查 | 验收项 | 状态 |
|---|---|---|
| [x] | ChemEq25 25 类独立检测 mAP@50 0.9859 | PASS（仅检测器子目标） |
| [x] | Streaming fixed2 116 帧 / 9.711 FPS / event_count=1 | PASS（benchmark harness） |
| [x] | 最新回归报告 813 passed / 2 xfailed | 报告通过，待冻结构建复跑 |
| [x] | Combined expert 性能复测 | CPU 5.39 FPS / CUDA 39.75 FPS，工程性能 PASS |
| [x] | blind_v1 冻结并只跑一次 | **FAIL：19 张漏报 42.1%** |
| [x] | 30 张 normal 探针 | 未达标/仅探针：FPR 13.33% |
| [x] | EHS 19 张清晰集 | 仅小样本探针：0 漏报上界仍 14.59% |
| [x] | 当前策略批准状态 | 未批准：`approved=false` |
| [x] | 整体安全验收 | **NO-GO** |

## 3. 未完成 / 阻塞项

| 检查 | 事项 | 状态 |
|---|---|---|
| [ ] | T10：EHS 来源授权与 27 条争议（8 high）裁决 | 待用户确认 |
| [ ] | T11：冻结构建全量测试、commit/diff hash、原始日志 | 待完成 |
| [ ] | T19：blind_v2 双人盲标、仲裁、去重、冻结后只跑一次 | 待完成 |
| [ ] | 传感器融合真实 provider 接入与端到端验收 | unavailable |
| [ ] | 当前策略最终批准 | `approved=false` |
| [ ] | ChemEq25 combined config 默认晋升 | 禁止；保持 opt-in |

## 4. 交付边界

- 没有修改核心代码。
- 没有重跑 blind_v1。
- 没有把检测器指标外推为整体安全指标。
- 没有把模拟模式、benchmark GT labels 或小样本探针冒充真实独立验收。
- 没有打包任何密钥或聊天记录。

## 5. 验证命令

```powershell
Set-Location 'D:\XHHinfo\projects\lab-safety-agent-v0.1\reports\release'
..\..\.venv\Scripts\python.exe verify_release.py
```

如果使用项目根目录的虚拟环境：

```powershell
Set-Location 'D:\XHHinfo\projects\lab-safety-agent-v0.1'
.\.venv\Scripts\python.exe reports\release\verify_release.py
```

验证通过只说明 Release 文件与记录哈希一致，**不代表项目整体验收通过**。
