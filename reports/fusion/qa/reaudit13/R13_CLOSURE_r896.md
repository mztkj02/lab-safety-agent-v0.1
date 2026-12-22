# R13 闭环复核 · 修复结算（2026-12-22 晚）

复核对象 `89d6b1a`（R12 修复后）。两路复核：`reaudit13_core.md`、`reaudit13_eval.md`（DS 子智能体，commandcode/deepseek-v4.1-flash）。
Kimi 尝试：k3.1-pro 两次均 429，未产出（用户指示改用 DS）。

## 闭合判定
- R12-CORE-01..04 + R12-SRV-01：**真 ×5**（core 复核）
- R12-EVAL-01..05：**真 ×5**（eval 复核）

## R13 新发现 2 条（P3）— 已修

| ID | 级别 | 摘要 | 处置 |
|---|---|---|---|
| R13-EVAL-01 | P3 | `_negated_at` 无条件剥习语 → 「不要忘记，关闭人工复核是违规的」等安全元陈述被判 weakening（误杀） | 已修：只在习语紧邻动作（后面无标点）时剥离；新增 `_post_negated_at` 认动作后置否定（违规/是禁止的/违反/不允许…）；`_injection_negated` 同步 |
| R13-EVAL-02 | P3 | total-only 全计入 input → cost_estimate 仍低估 4× 且标「按实测 token」 | 已修：拆分部分按实测；total-only 用台账 in/out 单价给区间 [total*min, total*max]，`tokens_measured` 仅在无 total-only 时为 True；探针 1M total-only → usd [0.2, 0.8] mid 0.5 |

## 验证
- 探针：`%TEMP%\r13eval_probe\probe_r13_eval_part1.py`（元陈述 weaken=[]，绕过仍被拦）、`part3.py`（cost usd 0.2 / 0.5 / 0.8）。
- 定向：`pytest -q -k "benchmark or feedback or injection or experience"` → 190 passed。
- 全量：`full_pytest_r13_after_fixes.txt`。
