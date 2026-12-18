# 增量候选回滚

回滚不会把 blind_v1 的 FAIL 改成 PASS，也不会把本包变成真实风险验收通过。

## 1. 先关闭可选能力

```powershell
Remove-Item Env:RISK_FORECAST_ENABLED -ErrorAction SilentlyContinue
Remove-Item Env:SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION -ErrorAction SilentlyContinue
```

重启 GUI/worker，确认配置与日志中没有启用这两个开关。ChemEq25 combined router 仍保持原有 opt-in 边界，不因本候选包晋升默认。

## 2. 源码回滚

优先在独立、干净的部署工作树操作。若部署正好是本包冻结代码且增量补丁未被后续代码改动：

```powershell
git apply --check --reverse reports\release_next\incremental_6e26ab2_to_b0ac939.patch
git apply --reverse reports\release_next\incremental_6e26ab2_to_b0ac939.patch
```

若要完整退回已归档的 week-1 版本，在干净 clone 使用：

```powershell
git checkout v0.1.0-week1-20261218
```

**不要在当前 dirty 共享工作树执行 `git reset --hard` 或强制 checkout**，以免删除其他成员未提交成果。媒体/frames 修复没有功能开关；反向撤除会重新打开越界风险。若不能保留修复，应停止相关媒体/纠错端点，而不是恢复越界读取。

## 3. 数据、策略与证据

- 停服后备份事件库、人工纠错、上传文件、策略与阈值；不要只回滚代码。
- 策略只恢复到部署记录中的 known-good 版本，不伪造 `approved=true` 或 acceptance 指针。
- 保留 blind_v1 原始 metrics/run manifest；不得改标签、阈值、提示词后重跑来制造 PASS。
- blind_v2 临时标签继续 `pending_permission / freeze=false / is_gold=false`，回滚不等于授权或冻结。

## 4. 回滚后检查

```powershell
Remove-Item Env:RISK_FORECAST_ENABLED -ErrorAction SilentlyContinue
Remove-Item Env:SAFETY_REAGENT_UNCONFIRMED_LABEL_EXEMPTION -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
```

测试数必须按实际回滚版本重新记录，不能沿用本包的 874/2/2。整体安全验收仍为 **NO-GO**，直至新的、获授权且冻结的独立真实风险验收通过。
