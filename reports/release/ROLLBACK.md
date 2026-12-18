# 回滚步骤

回滚目标：关闭未验收的可选变更，恢复已批准的策略/规则/权重，并保留可追溯的验收指针。不要用回滚掩盖 blind_v1 FAIL。

## 1. 停服与备份

```powershell
Set-Location 'D:\XHHinfo\projects\lab-safety-agent-v0.1'
# 停止 GUI / streaming / acceptance 进程后继续

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backup = "reports\release\rollback_backup\$stamp"
New-Item -ItemType Directory -Force -Path $backup | Out-Null
Copy-Item configs\strategy_current.json "$backup\strategy_current.before.json"
Copy-Item rules\lab_safety_rules.json "$backup\lab_safety_rules.before.json"
Copy-Item models\lab_items_yolo.thresholds.json "$backup\lab_items_yolo.thresholds.before.json"
```

如部署使用独立事件库、试剂登记表或人工纠错文件，也应在停服后备份；不要只备份代码而丢掉运行状态。

## 2. 关闭 ChemEq25 opt-in

```powershell
Remove-Item Env:SAFETY_LAB_YOLO_EXPERT_ROUTER -ErrorAction SilentlyContinue
Remove-Item Env:SAFETY_LAB_YOLO_EXPERT_CONFIG -ErrorAction SilentlyContinue
```

重启 GUI/worker，确认运行时不再加载 `lab_items_yolo.expert_router_chemeq25.json`。默认应回到原 `lab_items_yolo.expert_router.json` / CPU 配置。

## 3. 恢复策略与规则

先查看可用版本，再从部署记录中选择已批准的 known-good 版本：

```powershell
.\.venv\Scripts\python.exe src\main.py versions
.\.venv\Scripts\python.exe src\main.py rollback --version <known-good-version>
```

`rollback` 会恢复策略配置与对应规则快照。不要把 `<known-good-version>` 直接替换成当前未批准的 `v0.9-rules-fast`，除非部署记录明确证明它是批准版本。

## 4. 恢复权重与阈值（仅在哈希不符时）

```powershell
Get-FileHash models\lab_items_yolo.pt -Algorithm SHA256
Get-FileHash models\chemeq25_yolo11n.pt -Algorithm SHA256
Get-FileHash models\yolo11n.pt -Algorithm SHA256
Get-FileHash models\heinsight_chemical.pt -Algorithm SHA256
```

与 `MODEL_WEIGHTS_SHA256.txt` 不一致时，从可信备份恢复权重，然后重新运行 `scripts/check_env.py`。不要从 blind_v1 失败结果反推阈值或权重。

## 5. 验收指针与证据保留

- 上一次 acceptance 指针：`../acceptance/rollback_pointer.json`
- 当前 acceptance 指针：`../acceptance/last_pass.json`
- 上一次 run：`../acceptance/ppe_realtime/`
- 当前 run：`../acceptance/ppe_realtime_final/`

这些文件是证据指针，不是策略配置。不要手工篡改 `last_pass.json` 来制造“通过”；应保留旧 run，并在 known-good 构建上重新运行 acceptance 生成新指针。

## 6. 回滚后验证

```powershell
.\.venv\Scripts\python.exe scripts\check_env.py
.\.venv\Scripts\python.exe src\main.py status
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe scripts\run_acceptance.py `
  --input data\web_video\video_ppe_persist.mp4 `
  --out reports\acceptance\rollback_check `
  --run-id ppe_realtime_rollback `
  --weights models\yolo11n.pt `
  --expect-event ppe_missing `
  --gt-ppe-start 3 `
  --realtime
```

回滚后仍必须保留以下事实：

- blind_v1 已 FAIL，不能通过回滚改成 PASS。
- 当前策略在回滚前 `approved=false`。
- 传感器融合 unavailable。
- 冻结构建全量回归仍需单独完成并保存 commit/diff hash。

## 7. 源码回滚边界

本 Release 打包时 HEAD 为 `a08097a`，工作树为 dirty。若需源码级回滚，应在干净 clone 中 checkout 该提交，并按 `release_manifest.json` 的 diff hash 恢复已归档的 tracked diff；未跟踪文件必须单独归档。不要在工作树中直接 `git reset --hard`，以免丢失其他成员未提交成果。

Freeze 封包时会把实际 tracked diff 写入 `source_changes.patch`。在干净 clone 且 HEAD 与 manifest 一致时，可先检查再应用：

```powershell
git apply --check reports/release/source_changes.patch
git apply reports/release/source_changes.patch
```

该 patch 只覆盖 tracked 文件；`plugins/dsh-team-chat/` 与 Release 文件是未跟踪内容，需从 Release 归档单独恢复。应用后必须重新核对 `release_manifest.json` 中的 commit、diff hash、权重哈希并运行测试。
