# 1218noon 增量候选发布包

- Release ID：`1218noon-incremental-b0ac939`
- 代码基线：`1218noon@b0ac93970e8b19618ba842db98e3221e6563490a`
- 增量基点：`v0.1.0-week1-20261218` / `6e26ab237406e95cb5f152fc282ea5f69ce75a48`
- 打包工作树：**dirty=true**；完整状态、计数和差异摘要见 `release_manifest.json` 与 `source_status.txt`。

> **整体裁决仍是 NO-GO。** blind_v1 已冻结且只跑一次，结果 **FAIL：19 张、8 FN、样本漏报率 42.11%**。
> blind_v2 仍是 **pending / pending_permission / freeze=false / 非金标**。
> `874 passed / 2 skipped / 2 xfailed` 只是默认关闭开关的离线软件回归，**不是、也不能替代真实风险验收**。

## 交付什么

`incremental_6e26ab2_to_b0ac939.patch` 是旧 week-1 tag 到冻结 commit 的二进制增量补丁，范围仅 `app/`、`src/`、`ui/`、`tests/`。它交付：

1. **LabScope**：分析工作台、上传校验与旧报告保留、视频拖放/移除/替换、tabpanel 与事件详情焦点、复核刷新后保留详情、390px 无页面级横向溢出。
2. **媒体与 frames 边界**：原图只允许 `reports/uploads`；三处帧解析统一，拒绝目录穿越、危险帧名、frames 根 junction 和文件 symlink 越界；合法直接子帧仍可读/纠错。Windows 当前无 symlink 权限，相关 **2 项 skipped（WinError 1314）** 尚待有权限环境复验。
3. **安全规则修复**：slash 状态归一化、未确认 open/sealed 候选被吞修复，以及默认关闭的 `SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION` 窄豁免。窄豁免须同时满足 trusted precheck、完整检查、标签区可见、无 GHS、置信度与容器证据等条件；没有新盲测验证。
4. **风险预测可选接线**：`RISK_FORECAST_ENABLED` **默认关闭**；模拟 LLM 跳过，异常走降级字段。不得把该可选能力称为真实风险验收通过。

证据已复制到 `evidence/`，避免后续共享工作树变化改写本包口径。完整变更文件列表和补丁 SHA256 在 `release_manifest.json`。

## 应用与验证

在**干净** week-1 tag 工作树应用；不要直接在当前 dirty 共享工作树覆盖：

```powershell
Set-Location 'D:\XHHinfo\projects\lab-safety-agent-v0.1'
git apply --check reports\release_next\incremental_6e26ab2_to_b0ac939.patch
git apply reports\release_next\incremental_6e26ab2_to_b0ac939.patch
```

验证本包：

```powershell
.\.venv\Scripts\python.exe reports\release_next\verify_release.py
```

验证器检查包内哈希、SHA256 覆盖、证据快照、验收语义，以及补丁是否逐字节等于冻结 commit 的 Git diff。它按冻结 commit 校验，**不要求运行时 HEAD 停住**；后续仅文档提交不必重建，任何 `app/src/ui/tests` 改动都必须重建。

## 边界

- 不修改旧 tag、`reports/release` 旧包或本任务的 `app/src/ui/tests`。
- 补丁只含已提交代码，不含 dirty 工作树、无关报告、模型权重、凭据或 blind_v2 标签。
- 未重跑 blind_v1，未把 dev 回放、post-hoc 诊断或测试总数当作新盲测。
- 运行依赖、权重与基础环境仍沿用旧包对应材料；本包只交付增量代码、测试证据和裁决边界。
- 回滚见 `ROLLBACK.md`，后续可接活事项见 `FOLLOW_UP.md`。
