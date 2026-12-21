# 模型评测引擎 r878 —— 56 张基准 → 准确率 + 反应时间 + 1FPS 并发建议

> 目标（用户原话）：测试模型反应时间 + 准确率；用一直在用的 56 张图；**测前要告知会消耗 token/钱**；
> 基于用户给的模型必须**先跑一遍测试再实际接入应用**；跑完用「56 张的平均处理速度」算出**视频 1 秒 1 帧要多少并发**。
> 补充（17:26 / 17:30 / 17:33）：张数让用户自己选（8/16/32/56 或 1..56）；workers 也必须让用户自己填；
> 结果要讲清「实际看到的预警是几秒前的画面」。
> 状态：后端库 + CLI + 单测 + **真实模型实测**完成；**未**改 `app/server.py` / `ui/index.html`（接线是下一步），未 commit。

---

## 0. 实测数字（一句话版）

**用 `.env` 里当前配置的模型 `glm-4v-flash`（智谱免费，钞票成本 $0）跑满 56 张：**

| 指标 | 实测值（56 张 / workers=1） |
|---|---|
| 容器 AP50（GT = r786 AI 预标 439 框） | **0.0000**（TP 0/439，44 框，解析成功率 44.6%） |
| 单次反应时间 | **平均 3.51s**；p50 2.59s；**p95 7.33s**；最慢 24.85s；最快 0.73s |
| 45 张 56 张墙钟（单并发） | 196.5s |
| token | 输入 37,093 / 输出 6,687（≈662 in + 119 out 每张） |
| **建议并发（1FPS，安全系数 1.5）** | **6 个**（需求 5.26 → 取整 6；1FPS 最低 4 个） |
| 该并发下吞吐 | 1.711 FPS（6 / 3.507） |
| 费用 | **$0**（免费模型；token 配额仍算） |

**并发实测反证（56 张 @ workers=4）**：墙钟 54.0s → 实测吞吐 **1.104 FPS** ≥ 1 FPS，0 次失败（免费模型 4 并发没限流），
即「1FPS 最低 4 个并发」在真实并发下成立；此时每帧摊 **0.906s**，预警滞后中位 **3.96s**（= 2.85s 延迟 + 1.11s 排队）。

**准确率的结论要说清**：AP50 = 0 不是管道坏了，是 **glm-4v-flash 根本不会做 bbox**——它 56 张里只有 25 张给出有效框
（18 张返回的 JSON 没有 `boxes` 字段、7 张给空框、6 张的框缩放后面积不足 1px 被丢弃），44 个框一个都没压上 GT（另有 5 张坐标越界）；
这与 r816/r873 横评里 glm 的 bbox 分数 .0000 一致。
同一套评分代码用「GT 当预测」自检得到 **AP50 = 1.0000**（单测里固定断言，见 §5），所以评分链路是对的。
**要拿到有意义的 AP50，得用会做 bbox 的模型（DeepSeek V4.1 Flash / Kimi 3.1 Pro / 本地 qwen3-vl:8b）**——
本次拿不到 CommandCode Key（`COMMANDCODE_API_KEY` 未配置），本地 qwen3-vl:8b 正被别的 agent 占着 GPU（7.3/8.1 GB），
按「不要抢 GPU」的约定没动它。这一步留给接线前一键复测（`--model` 换个名字即可）。

---

## 1. 用户四件事怎么落地的

| 用户要求 | 落地方式 |
|---|---|
| 测反应时间 + 准确率 | `run_model_benchmark()` 一次跑完：每张记 `latency_s`（mean/p50/p95/max）、算 AP50/TP/preds/recall/precision、记解析成功率与失败数 |
| 一直用的 56 张图 | `load_bench(n_images=k)` 读 `data/benchmark56/benchmark.json`（bench-pack 的 56 张副本），没有就回退 r786 原始 GT；两条路都是同一批图、同一份 439 container GT |
| 测前告知 token/钱 | `estimate_cost()` + CLI 默认**只打印预估单就退出**；必须 `--yes` 才真跑；`--max-cost-usd` 超了直接拒跑（exit 3） |
| 先测试再接入 | 评测独立成库（`src/`）+ 独立 CLI（`scripts/`），不碰运行中的应用；UI 接线时先调它、拿到数字再决定用不用这个模型 |
| 1 秒 1 帧要多少并发 | `recommend_concurrency()`：`ceil(平均延迟 × 目标FPS × 安全系数)`，再向上取整到常用档（1/2/4/6/8/12/16） |
| 张数用户自选 | `n_images=k` / CLI `--n k`（默认 16）、`--all` → 56；结果里 `bench.subset_note` 明确写「前 k 张是 56 张子集，k 越大越准」 |
| workers 用户自填 | CLI `--workers 1..16`（默认 = 推荐值），CLI 打印「建议值 X，可自行改」；结果里 `workers_used` 记实际值 |
| 预警滞后几秒 | `alert_lag_seconds`：`lag ≈ 单次延迟 + 排队等待`（1FPS 到达、Erlang-C 近似），给 p50 / p95 两种 + 饱和标记 + 一句人话 `human_summary` |

---

## 2. 模块 API（`src/model_benchmark_r878.py`）

```python
estimate_cost(n_images=56, model=None, workers=1,
              avg_latency_s=None,                    # 实测平均延迟（不传用 4–8s 经验区间）
              in_tokens_per_image=1000,
              out_tokens_range=(500, 1000),
              usd_per_mtok_in=None, usd_per_mtok_out=None,
              safety=1.5, target_fps=1.0) -> dict
```
返回 `{tokens:{in_total,out_total_range,...}, cost:{usd_low,usd_high,usd_mid,basis,disclaimer},
time:{workers, wall_seconds_range, wall_human_range, worst_case_seconds, sequential_seconds}}`。
价格表内置 `PRICE_TABLE`（glm-4v-flash / 本地 ollama = 0；DS V4.1 Flash = 经验 $0.00045/张，标注「额度计费、单价未公开」）；
**价格未知就只报 token、不瞎报钱**，并允许 `usd_per_mtok_in/out` 或 CLI `--price-in/--price-out` 覆盖。

```python
run_model_benchmark(llm_call, images=None, gt=None, n_images=56, workers=1,
                    on_progress=None, model_name="", prompt=BBOX_PROMPT,
                    target_fps=1.0, safety=1.5, keep_items=True) -> dict
```
- `llm_call(image_path, prompt) -> {"text", "usage", "latency_s", "error"}`，**可注入**（单测用 fake，不联网）。
- `images=None` 时自动 `load_bench(n_images)`；`gt` 可外部覆盖（同序同长）。
- 返回（节选，UI 直接可用）：
```python
{
  "schema": "model-benchmark-r878-v1", "model": "...", "workers_used": 4, "n_images": 56,
  "bench": {"source","is_subset","subset_note"},
  "accuracy": {"ap50","tp","gt","preds","recall","precision",
               "parse_ok","parse_rate","failed_requests","detected_scales",
               "avg_preds_per_image","note"},
  "latency":  {"mean_s","p50_s","p95_s","max_s","min_s","total_s","all_requests"},
  "tokens":   {"prompt_tokens","completion_tokens","total_tokens","n_with_usage"},
  "wall_s": 54.0, "wall_human": "54 秒",
  "concurrency": {"required_workers","recommended_workers","min_workers_for_1fps",
                  "expected_fps_at_workers","capped_by_max_workers","note"},
  "recommended_workers": 6, "min_workers_for_1fps": 4,      # 顶层冗余，UI 好取
  "per_frame_seconds": {"mean":0.906,"p50":0.713,"p95":2.062},
  "processing_fps_at_workers": 1.104,
  "alert_lag_seconds": {"workers":4,"p50_s":3.961,"p50_queue_wait_s":1.111,
                        "p95_s":None,"p95_saturated":True,"saturated":True,"method":"erlang_c_mmN"},
  "human_summary": "当前 workers=4：平均每次识别 3.623 秒，摊到每帧约 0.906 秒 ≈ 1.104 FPS；…",
  "cost_estimate": {…estimate_cost 结构…},
  "items": [ {sample_id, latency_s, n_pred, scale, parse_ok, usage, boxes} … ],
  "limits": […]
}
```

```python
recommend_concurrency(latencies, target_fps=1.0, safety=1.5,
                      standard=(1,2,4,6,8,12,16), max_workers=16) -> dict
alert_lag(latencies, workers, target_fps=1.0) -> dict     # p50/p95 lag + 饱和标记
per_frame_seconds(latencies, workers) -> {"mean","p50","p95"}
processing_fps(latencies, workers) -> float
load_bench(n_images=56) -> {"items":[{sample_id,image,width,height,gt_container,gt_heat}], "source", "is_subset", "subset_note"}
parse_boxes(text, width, height, scale_mode="auto") -> {"boxes":[{xyxy,confidence,type}], "scale", "ok"}
detect_coordinate_scale(coords, width, height) -> "pixel"|"norm_0_1000"|"norm_0_1"|"out_of_range"|"empty"
ap50(records, cls=0, iou_thr=0.5) -> {"ap50","tp","gt","preds","recall","precision"}
build_llm_call(model=None, base_url=None, api_key_env="SAFETY_LLM_API_KEY", image_format=None, ...) -> llm_call
run_with_pilot(llm_call, n_images, pilot_images=1, workers, ...) -> dict   # 先用 1 张校准，再跑全量
```

**坐标尺度自动判定**（横评发现模型常回 0–1000 归一化）：值 ≤1.5 → 0–1；坐标超出图边长且落在 900–1000 → 0–1000；
坐标超出图边长且被放大 ≥1.15 倍（如 300px 宽的图回 700）→ 0–1000；否则按像素。判定后 ×W/1000、×H/1000 并夹到图内。
结果里 `accuracy.detected_scales` 给出每张的判定分布（本次 56 张：pixel 21 / unknown 18 / norm_0_1000 4 / out_of_range 5 / norm_0_1 1 / empty 7）。

---

## 3. CLI（`scripts/model_benchmark_r878.py`）

```bash
# ① 只看会花多少（默认 16 张；不加 --yes 一定不真跑）
python scripts/model_benchmark_r878.py --model glm-4v-flash --n 16

# ② 真跑 16 张、4 并发
python scripts/model_benchmark_r878.py --model glm-4v-flash --n 16 --workers 4 --yes

# ③ 全量 56 张 + 落盘
python scripts/model_benchmark_r878.py --model glm-4v-flash --all --workers 4 --yes --json out.json

# ④ 先 1 张 pilot 校准耗时/token，再跑 32 张
python scripts/model_benchmark_r878.py --model deepseek/deepseek-v4.1-flash --n 32 --pilot --yes

# ⑤ 换端点（ollama / CommandCode / 自建）
python scripts/model_benchmark_r878.py --base-url http://127.0.0.1:11434/v1 \
    --model qwen2.5vl:3b --api-key-env OLLAMA_API_KEY --n 8 --yes

# ⑥ 花钱闸门：预估超过 $0.01 就拒跑（exit 3）
python scripts/model_benchmark_r878.py --model deepseek/deepseek-v4.1-flash --all --max-cost-usd 0.01 --yes
```

| 参数 | 说明 |
|---|---|
| `--model` | 模型名（默认读 `.env` 的 `SAFETY_LLM_MODEL`） |
| `--base-url` / `--api-key-env` / `--image-format` | OpenAI 兼容端点 / Key 环境变量名 / `base64`(智谱，无前缀) 或 `data_uri` |
| `--n`/`--limit`（默认 16）、`--all`（=56） | 测多少张（前 k 张） |
| `--workers`（默认 = 推荐值，1..16） | 并发；超范围 exit 2 |
| `--target-fps`（1.0）/`--safety`（1.5） | 并发建议的目标帧率与安全系数 |
| `--pilot` | 先 1 张量单张延迟/token，再跑全量 |
| `--yes` | 确认花钱；**不传只打印预估单** |
| `--max-cost-usd` | 预估超上限直接拒跑（exit 3） |
| `--price-in`/`--price-out` | 自填单价（USD/百万 token） |
| `--json`（`--no-items`） | 结果落盘 / 不带每张明细 |
| `--dry-run` | 同不加 `--yes` |

**测前告知单**（实测截图字样，56 张 / DS V4.1 Flash / w=8）：

```
⚠  测前告知：这一步会消耗 token / 可能花钱（模型 deepseek/deepseek-v4.1-flash）
  题目张数    : 56 张（56 张全量）
  并发 workers: 8（建议值 12，可自行改 1–16）
  输入 token  : ≈56,000（1000 / 张）
  输出 token  : ≈28,000 – 56,000
  预计费用    : $0.02016 – $0.03024（约 $0.0252）  [经验单价 $0.00045/张 ±20%]
  预计耗时    : 28 秒 – 56 秒（经验区间 4–8s/张（未实测，跑 pilot 可校准））
  最坏情况    : 不超过 1.4 分钟（全部按 8.0s/张 × 安全系数 1.5）
  计费口径    : 估算仅供参考，最终以 provider 实际账单为准
（未真跑。确认无误后加 --yes）
```

---

## 4. 实测记录（可复现）

全部是 `glm-4v-flash`（.env 当前配置）+ `data/benchmark56`（56 张，439 container GT = r786 AI 预标）。
证据文件：`reports/fusion/qa/bench_r878_glm4vflash_w1.json`、`bench_r878_glm4vflash_w4.json`、
`bench_r878_real_summary.json`、`bench_r878_glm_pilot16.json`。

### 4.1 56 张 @ workers=1（干净的延迟基线）

| 项 | 值 |
|---|---|
| AP50 | 0.0000（TP 0 / gt 439 / preds 44 / recall 0.0 / precision 0.0） |
| 解析成功率 | 44.64%（25/56 张至少给出 1 个有效框；31/56 没给出：18 张 JSON 里没有 boxes 字段、7 张空框、6 张框缩放后面积 <1px 被丢。失败请求 0 = 网络层全成功） |
| 延迟 | mean **3.507s**，p50 2.59s，p95 **7.329s**，max 24.848s，min 0.732s |
| token | 37,093 in / 6,687 out（≈662 + 119 每张） |
| 墙钟 | 196.5s |
| 建议并发 | **6**（需求 5.26 → 6），1FPS 最低 4，expected_fps@6 = 1.711 |
| per_frame(w=1) | mean 3.507 / p50 2.59 / p95 7.329（单并发 = 延迟本身） |
| 预警滞后 | 饱和（3.5s 延迟 > 1 个槽位/秒），说明 1 个并发撑不住 1FPS |
| 费用 | $0（免费模型） |

### 4.2 56 张 @ workers=4（真实并发反证）

| 项 | 值 |
|---|---|
| 墙钟 / 实测吞吐 | **54.0s** → **1.104 FPS**（≥ 1 FPS ✓，说明 4 个并发就能顶 1FPS） |
| 延迟 | mean 3.623s（与 w=1 的 3.507s 基本一致 → 免费模型没限流），p50 2.85s，p95 8.247s，max 18.169s |
| 失败请求 | 0 |
| per_frame | mean 0.906s / p50 0.713s / p95 2.062s |
| 建议并发 | 6（同 w=1） |
| 预警滞后 | p50 **3.961s**（2.85 + 1.11 排队）；p95 饱和（8.25s 延迟 > 4 槽，最差情况扛不住） |
| 人话 | 「当前 workers=4：平均每次识别 3.623 秒，摊到每帧约 0.906 秒 ≈ 1.104 FPS；你看到的预警约 3.961 秒前的画面；最差情况（p95）当前并发扛不住，会排队」 |

### 4.3 pilot → 全量（CLI 真跑 16 张 @ workers=4）

- pilot 1 张：5.547s，710 in / 56 out → 用这个实测值重算预估：**墙钟预估 23s，实际 21.73s（误差 5.5%）**。
- 全量 16 张：AP50 0.0009（1 TP / 144 GT），解析 56.25%，延迟 mean 3.233 / p50 2.171 / p95 7.735，
  建议并发 6、1FPS 最低 4、吞吐 1.237 FPS，滞后中位 2.431s。

### 4.4 样本量扫描：同样 56 张里取前 k 张（说明「k 越大越准」）

| n | AP50 | 延迟 mean | p95 | 建议并发 | 1FPS 最低 |
|---:|---:|---:|---:|---:|---:|
| 8 | 0.0 | 2.971s | 5.537s | 6 | 3 |
| 12 | 0.0 | 4.644s | **14.844s** | **8** | 5 |
| 16 | 0.0 | 4.244s | **11.206s** | **8** | 5 |
| 32 | 0.0 | 3.608s | 7.805s | 6 | 4 |
| **56** | 0.0 | **3.507s** | **7.329s** | **6** | **4** |

**读法**：n=12/16 恰好撞上几个慢样本（p95 14.8s / 11.2s），把建议并发推到 8；n≥32 收敛回 6；
n=8 平均延迟偏低（2.97s）也会低估。所以**推荐用 56 张全测**拿稳定的并发建议，n=8/16 只当「便宜探路」。
（AP50 这里恒为 0，是因为 glm 本身不行，区分不出样本量的差别；换个会做 bbox 的模型这条曲线才有意义。）

### 4.5 n=8/16/32/56 的耗时 / 费用（按实测 3.507s/张 校准）

| n | in tok | out tok | DeepSeek V4.1 Flash 费用 | w=1 耗时 | w=4 耗时 | w=4 最坏 |
|---:|---:|---|---:|---:|---:|---:|
| 8 | 8,000 | 4,000–8,000 | $0.0029 – $0.0043 | 29s | **8s** | 11s |
| 16 | 16,000 | 8,000–16,000 | $0.0058 – $0.0086 | 57s | **15s** | 22s |
| 32 | 32,000 | 16,000–32,000 | $0.0115 – $0.0173 | 113s | **29s** | 43s |
| 56 | 56,000 | 28,000–56,000 | **$0.0202 – $0.0302**（≈$0.025） | 197s | **50s** | 74s |

`glm-4v-flash` 全档 **$0**（免费模型，只吃配额）：n=8/16/32/56 在 w=4 下约 8s / 15s / 29s / 50s。
（token 估算按 prompt+图 ≈1000 in、JSON ≈500–1000 out；本次实测 glm 只有 662 in / 119 out，
因为免费模型输出很短——真跑 DSL/大模型输出更长，用上界更稳妥。）

### 4.6 在 bench-pack 的 `data/benchmark56/` 上复测（同一批图，确认新包可用）

bench-pack 建好 `data/benchmark56/benchmark.json` + `images/` 后，`load_bench()` 自动优先读它（没有才回退 r786）。
在它上面用 CLI 复跑了一遍 56 张 @ workers=4（证据 `bench_r878_bench56_full56_w4.json`）：

| 指标 | benchmark56 包 @ w=4 | 之前 r785/r786 路径 @ w=4 |
|---|---:|---:|
| AP50 / TP / preds | 0.0 / 0 / 41 | 0.0 / 0 / 40 |
| 解析成功率 | 44.64%（25/56） | 42.86%（24/56） |
| 延迟 mean / p50 / p95 / max | 3.313 / 2.391 / 8.136 / 16.732s | 3.623 / 2.85 / 8.247 / 18.169s |
| 墙钟 / 实测吞吐 | 50s / 1.207 FPS | 54s / 1.104 FPS |
| 建议并发 / 1FPS 最低 | 6 / 4 | 6 / 4 |

两条路读的是同一批图、同一份 r786 GT，结论一致（第二遍平均快 ~0.3s，属正常时段波动）。另在包上跑了 8 张 @ w=4 的快速验证：
`bench_r878_bench56_verify_n8.json`（mean 2.93s、7/8 解析、建议并发 6、1FPS 最低 3）。

---

## 5. 单测（`tests/test_model_benchmark_r878.py`，**39 passed**）

| 组 | 覆盖 |
|---|---|
| AP50 正确性 | 全对 → 1.0；1 TP + 1 FP 的已知例 → 0.5；IoU 0.4 → 0；重复预测只算 1 TP；空 GT 不崩 |
| 坐标尺度 | pixel / 0–1000（超边、按比例放大）/ 0–1 / out_of_range / empty；归一化 ×W,H 还原；越界夹住 |
| 解析 | ```json 围栏、夹带解释文字、`{"boxes":[]}`、乱码、缺 boxes 字段 |
| 延迟统计 | 已知 4 值的 mean/p50/p95/max；空输入；负值过滤 |
| 并发建议 | 6s→12（需求 9）；0 延迟→1；无样本→1；1e6 延迟→触顶 16 且标记；target_fps=2→4；safety=1 时 3 |
| 预警滞后 / 每帧 | 够并发时 lag ≥ 延迟且合理；不够时饱和并置 None；`per_frame = 延迟/workers`、`fps = workers/延迟` |
| 费用估算 | 免费模型 0；n 线性放大；未知模型只报 token；`--price` 覆盖 + workers 摊薄耗时 |
| 题目加载 | n=8 子集 / n=56 全量 / 439 container；前 k 张是 56 张的前缀 |
| 端到端（fake llm） | AP50 1.0 + 解析率 + token 汇总 + 建议并发 + per_frame + lag + 人话；失败与解析失败计数；进度回调；workers 超限裁到 64；0 延迟不崩；全失败不崩 |
| pilot → 全量 | 调用次数 = 1 + n；pilot 延迟进 pre_run_estimate（`latency_basis = 实测单次延迟`）；只跑 pilot 的边界 |

```bash
.\.venv\Scripts\python.exe -m pytest tests/test_model_benchmark_r878.py -q   # 39 passed
```

---

## 6. 给 UI 用（下一步，不在本次改动范围）

建议接线只做「薄壳」，评测逻辑全在库里：

1. **选张数**：下拉/滑杆 n ∈ {8,16,32,56} 或 1..56，默认 **16**；旁边一句「56 张里的前 n 张；越大越准，建议最后用 56 全测」。
2. **选 workers**：数字输入 1..16，默认 = 上次结果的 `recommended_workers`；提示「只是建议，可自行改小/改大」。
3. **点「预估」**（不花钱）：调 `estimate_cost(n_images=n, model=当前模型, workers=w)`，展示 token 区间 / 费用区间 /
   耗时区间 / 最坏上限，外加固定声明「估算仅供参考，以实际账单为准」。UI 侧同时给 `--max-cost-usd` 等价的输入。
4. **点「开始测试」**：二次确认弹窗（费用 + 张数 + workers）→ 调 `run_model_benchmark(..., on_progress=…)`；
   进度条用 `on_progress(done, total, info)`（info 里有 sample_id / latency_s / n_pred）。
5. **结果卡**（字段直接用）：
   - 准确率：`accuracy.ap50`、`recall`、`parse_rate`（解析不出来的比例要显式展示，否则用户会误以为模型“什么都没看到”）。
   - 反应时间：`latency.mean_s / p50_s / p95_s / max_s`。
   - 并发建议：`recommended_workers` + `min_workers_for_1fps` + `expected_fps_at_workers`，标注「建议」。
   - 每帧与吞吐：`per_frame_seconds.mean/p50/p95`、`processing_fps_at_workers`。
   - **预警滞后**：`alert_lag_seconds.p50_s / p95_s`，直接渲染人话 `human_summary`。
   - 费用：`cost_estimate.tokens` + `cost_estimate.cost`（价格未知时显示 token，别编钱）。
6. **接应用前的闸门**：把本次结果的 AP50 / 解析率 / 平均延迟当准入条件（例如 AP50 低于阈值、或 1FPS 最低并发 > 16 就提示「这个模型不适合实时」），
   通过后再写进应用配置。UI 只需读结果 dict，不需要重算任何指标。

---

## 7. 边界与局限（照实说）

1. **GT 是 AI 预标**（r786 / benchmark56，「pending user confirmation」），不是人工确认、不是 gold、不能当验收依据；AP50 只是诊断。
2. **本次 AP50 = 0 是模型能力问题**，不是评分或尺度判定 bug：同一套评分代码在单测里用「GT 当预测」得 1.0；
   本次 56 张里只有 25 张给出有效框（18 张 JSON 没有 boxes 字段、7 张空框、6 张框缩放后面积 <1px 被丢、5 张坐标越界），
   说明 glm-4v-flash 的 bbox 输出本身就不可用。
3. **没跑到会做 bbox 的模型**：`COMMANDCODE_API_KEY` 未配置（DS latest 跑不了），本地 `qwen3-vl:8b` 正被别的 agent 占用 GPU（7.3/8.1GB），
   按约定没抢。接线前用 `--model deepseek/deepseek-v4.1-flash`（56 张约 $0.02–0.03）复测一次即可补上真实 AP50。
4. **并发建议只是建议**：模型是「平均延迟 × FPS × 安全系数」的静态估算，实际 provider 限流、网络抖动、图片大小都会变；
   workers 允许用户任意改，改小会排队（`alert_lag_seconds.saturated=true`）、改大可能被限流（结果里 `failed_requests` 会涨）。
5. **延迟含网络与排队**：同一模型不同时段波动大（本次 p95/max 分别 7.3s/24.8s，说明偶发长尾），单次测量不要当 SLA。
6. **erlang_c_mmN 是近似**：1FPS 到达、服务时间近似指数分布；确定性到达/固定服务时间下排队会略小于估算，方向偏保守。
7. **token 以账单为准**：免费模型 `usage` 也给，但价格按 0 算；付费模型单价未公开时只报 token。
8. 未改 `app/server.py` / `ui/index.html`（ux-frontdoor 正在改），未 commit。

---

## 8. 文件清单

| 文件 | 说明 |
|---|---|
| `src/model_benchmark_r878.py` | 评测库（预估/评测/并发/滞后/尺度判定/默认客户端/pilot） |
| `scripts/model_benchmark_r878.py` | CLI（测前告知、`--yes` 闸门、`--max-cost-usd`、`--pilot`、`--json`） |
| `tests/test_model_benchmark_r878.py` | 39 条单测（fake llm，不联网） |
| `reports/fusion/qa/bench_r878_glm4vflash_w1.json` | 56 张 @ w=1 实测详情 |
| `reports/fusion/qa/bench_r878_glm4vflash_w4.json` | 56 张 @ w=4 实测详情 |
| `reports/fusion/qa/bench_r878_real_summary.json` | 两轮汇总 + 子集扫描 + 每张延迟 |
| `reports/fusion/qa/bench_r878_glm_pilot16.json` | CLI pilot→全量 16 张 |
| `reports/fusion/qa/bench_r878_bench56_full56_w4.json` | 在 `data/benchmark56` 包上复测 56 张 @ w=4 |
| `reports/fusion/qa/bench_r878_bench56_verify_n8.json` | 在 `data/benchmark56` 包上 8 张快速验证 |
| `reports/fusion/qa/MODEL_BENCHMARK_r878.md` | 本报告 |
