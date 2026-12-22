# R18 闭环复核 · 修复结算（2026-12-22 晚）

复核对象：R17 残余修复后（`r17 residual fixes` + GUI 报告提交）。`reaudit18_closure.md`（DS 子智能体）。

## 结果：R17 两条闭合 = 真；新编号发现 0
- R17-01 闭合：save/reset 在途 + loadPreferences 的假警告消失（「已保存，下一轮生效」/「已恢复默认」）。
- R17-02 闭合：未知模型单边价 → 同价估算 + stderr 警告；deepseek 单边/双侧/无价都正确；maxcost 0.5 拒跑。
- 回归：正常保存/重置/在途编辑/doubleSave/populationRebind/retention 守卫 全部通过。

## 新观察 O-1（P3，R17-01 修复引入）— 已修
save↔reset 交叉在途、较早响应晚到时，R17-01 去掉 seq 守卫的成功分支会旧响应回填
（A: UI 8/「已保存」vs server 2；B: UI 2/「已恢复默认」vs server 5）。
**处置**：成功条件加回 `&& saveSeq === prefsSaveSeq`（与 R17-01 的 edit-epoch 条件并存）→ 只认最新请求
且无新编辑才 fill。这是 R17-01 的精确收口（不是原 seq 依赖的复辟）。
