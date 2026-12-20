# PPE豁免政策 + GUI“此时为高危实验”开关 r773

- 用户口径：**“PPE缺失不能算一个大问题；在GUI加上一个‘是否此时为高危实验’，如果是的话再要求PPE全套。”** “只要不是高危实验都可以豁免；这个实验是否危险让用户自己填。”
- 规则：`ppe_missing` 默认**豁免/不计风险**；只有用户填写/勾选 **高危（experiment_risk_level=high）** 时才要求PPE全套（手套+护目镜+实验服），未全套才计`ppe_missing`。**系统不得仅凭图像自动判高危**；未知/低/中危→豁免。
- 实现：
  - `config/ppe_exemption_policy_r773.json`（用户可调、version r773、high_only/default unknown）。
  - `src/ppe_exemption_policy.py`：纯函数 `apply_ppe_exemption(status,risk_types,experiment_risk_level)`、`apply_ppe_exemption_to_findings(findings,level)`；不mutate、无自动确认、无自动高危。
  - `ui/index.html`：主分析表单在“运行分析”上方新增 checkbox **“此时为高危实验”**（id `highRiskExperiment`，默认关闭）+说明“默认关闭：PPE缺失豁免、不计风险；只有勾选才要求PPE全套”；JS提交 `high_risk_experiment=true/false`。
  - `app/server.py /api/analyze`：读取 `high_risk_experiment`；在报告保存/事件入库前调用 `apply_ppe_exemption_to_findings`：非高危→移除`ppe_missing` findings到`ppe_exempted_findings`并重算summary；高危→保留PPE finding。payload记录`high_risk_experiment`,`experiment_risk_level`,`ppe_exemption_policy`,`ppe_exempted_findings`,`ppe_exemption_applied`。
  - 扩展共识/holdout 按新policy重算：PPE-only→no；混合剥离ppe保留其他类。
- 测试：`tests/test_ppe_exemption_policy.py` **25 passed**（含findings helper）；`tests/test_gui_high_risk_ppe_r773.py` **3 passed**（GUI开关/默认豁免/高危保留，含server集成）；并更新 `test_gui_a11y.py` 基线（新增控件使文档高度1000→1096，无横向溢出）与 `test_server_api.py`/`test_events.py` 两处旧PPE期望（显式高危）。全量见回归记录。
- 影响（扩展r774）：74阳性全部gold；状态 no44/partial26/yes4；in-scope53（yes4/partial20/no29）；**PPE豁免24行（in-scope20）**→in-scope类型只剩热源3、试剂22；food2仅out-of-scope；spill/packaging/bulging仍0。
- 边界：**这是用户确认的新PPE口径**；不是自动确认/验收；盲评/旧报告保留历史；来源授权仍pending；7类覆盖仍不全（外部采集继续）。
