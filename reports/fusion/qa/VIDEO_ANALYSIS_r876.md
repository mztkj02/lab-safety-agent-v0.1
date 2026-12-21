# 视频上传 → 真分析 → 至少 1 帧/秒（r876）

> 归属：视频/上传链路后端引擎 · 分支产物不 commit
> 状态：**引擎已落地，实测达标**（CommandCode DeepSeek V4.1 Flash，12 并发 60 帧 = **1.674 FPS**；8 并发 24 帧 = **1.042 FPS**，刚过线）
> 未接线：`app/server.py` / `ui/index.html` 另有 agent 在改，本轮**没有碰**，接线留下一步。

## 1. 一句话结论

上传视频后不再只抽 4 张「示意帧」：按时间戳**每 1 秒取 1 帧**（24s → 24 帧、60s → 60 帧，实测每秒覆盖 1.000 帧），线程池并发调用视觉模型逐帧跑 prompt v3.1 全文，输出帧级风险结论 + 合并后的时间线事件。
真实模型实测：**CommandCode DeepSeek V4.1 Flash 在 12 并发下 60 帧 / 35.8s = 1.674 FPS，24 帧 / 19.2s = 1.247 FPS；8 并发 24 帧 / 23.0s = 1.042 FPS**——`≥1 帧/秒` 达标，但 8 并发只是刚过线，**建议默认 8、批量场景用 12**。
智谱 `glm-4v-flash`（免费档）同样 24 帧要 39.7s = **0.605 FPS，不达标**，且置信度大量为 0、几乎全报 yes，不适合作为视频链路引擎。

## 2. 需求与做法对照

| 需求（用户原话） | 本轮做法 | 证据 |
| --- | --- | --- |
| 上传视频 → **真分析** | 复用 `src/llm.py` 真实视觉客户端（`.env` / `configs/llm_config.json`），逐帧真调模型；无 Key 才退 `MockLLM` 并在结果里标 `simulated` | `llm.mode=api`、`prompt.sha256_16=2438252da66c7c47`、60 帧 60 次真实调用、0 失败 |
| **至少 1 帧/秒** | `fps=1.0` 严格每 1s 取 1 帧，帧时间戳取**实际解到那一帧**的 ts；`sample_coverage_fps` 校验 | 24s→24 帧（t=0..23）、60s→60 帧，`sample_coverage_fps=1.0` |
| 现状只是演示 | `pipeline.py` 仍走 `VideoFrameExtractor(max_frames=4)`；新模块独立，不改旧路径 | 未修改 `pipeline.py` |
| 吞吐要求 | ThreadPoolExecutor 并发；`measured_fps = 帧数 / 墙钟秒` 落进 meta | 见 §5 实测表 |

## 3. 架构

```
video.mp4
  │  cv2.VideoCapture 解码（短片顺序解码；>180s 或 >9000 原生帧自动 seek）
  ▼
sample_frames(fps=1.0, max_frames=120, max_side=896)
  │  每帧存 JPEG（runs/video_r876/<stem>/f00000_t0000.00.jpg），
  │  记录 {index, t, frame_path, width, height}；超限截断标 truncated
  ▼
ThreadPoolExecutor(workers=8..12)
  │  每帧 prompt = 「本次任务：视频单帧，第 i/n 帧，t=xx.xx s」 + prompt v3.1 全文 + 输出约束
  │  调 llm.analyze_image()（BaseLLM）或注入的 callable(frame, prompt)
  │  单帧异常 → 只在该帧记 error，不影响其它帧
  ▼
normalize_frame_payload
  │  risk_types 只留 4 个 core 类型；gap 类型（food/drink、容器鼓胀、ppe）单独记 gap_types；
  │  注册表查不到的类型记 unknown_types，不静默吞
  ▼
build_timeline
  │  同类型**连续采样帧**合并：start_t / end_t / count / max_conf / covered_s / start_index / end_index
  │  失败帧视为「未知」→ 强制断开事件，不许把没看清的那秒拼成持续风险
  ▼
VideoAnalysisResult(dict)
   meta{时长, 采样帧数, fps, wall_s, measured_fps, meets_1fps, …}
   frames[{t, frame_path, risk_types, status, confidence, evidence, review_needed, error}]
   timeline[…事件…] · summary{类型计数/状态计数/事件数}
```

**为什么没有复用现成两条视频路径**（都读过源码）：

- `tools.VideoFrameExtractor`：按 `max_frames`（默认 4）在全片**均匀取点**，是演示用示意帧；4 帧撑不起每秒时间线，也看不出风险起止。
- `streaming.StreamingAnalyzer`：实时源的 newest-wins 队列，队列满丢最旧帧，**设计上就不保证每帧都分析**，与「每秒都要分析」相反。
- 真正复用到的：`src/llm.py`（客户端、协议路由、`extract_json` 容错、429 退避重试）、`src/risk_registry.py`（风险类型白名单校验）、r816 的 prompt v3.1 全文。

## 4. 用法

### CLI

```bash
# 默认：用 .env / configs/llm_config.json 的模型；没 Key 自动 mock 并标 simulated
python scripts/video_analyze_r876.py --video demo.mp4 --fps 1 --workers 8 --out out.json

# 临时换端点（Key 只从环境变量名读，不进命令行）
python scripts/video_analyze_r876.py --video demo.mp4 --fps 1 --workers 12 \
  --base-url https://api.commandcode.ai/provider/v1 \
  --model deepseek/deepseek-v4.1-flash \
  --api-key-env COMMANDCODE_API_KEY --image-format data_uri --reasoning-effort off \
  --max-frames 120 --out out.json

# 不联网自检
python scripts/video_analyze_r876.py --video demo.mp4 --mock --max-frames 4

# CI/验收：吞吐 <1.0 FPS 直接退出码 3
python scripts/video_analyze_r876.py --video demo.mp4 --workers 8 --require-1fps
```

主要参数：`--fps`（默认 1.0）、`--workers`（8）、`--max-frames`（120，超限截断并注明）、`--max-side`（896，帧长边压缩）、`--start-t`、`--frames-dir`、`--prompt`、`--timeout`。
退出码：0 正常；1 运行异常；2 全部帧失败；3 `--require-1fps` 未达标。

### Python API

```python
from video_analyzer_r876 import analyze_video, sample_frames, MockLLM  # noqa
from llm import build_vision_llm

result = analyze_video("demo.mp4", fps=1.0, workers=12, max_frames=120,
                       llm=build_vision_llm())          # 或 llm=None 自动读配置
print(result["meta"]["measured_fps"], result["timeline"])

# 只抽帧（不调模型，适合先看采样是否够）
sampled = sample_frames("demo.mp4", fps=1.0, max_frames=60)
```

## 5. 实测（真调模型，非 mock）

方法：用 `ui/examples/` 的 6 张图合成**每秒画面都变**的演示视频（640×640、5 fps 编码、24s / 60s 两段），`fps=1.0` 采样后真调端点。所有数字取自 `reports/fusion/qa/video_analysis_r876_*.json` 的 `meta`。

| 端点/模型 | 并发 | 帧数 | 墙钟 s | 其中抽帧 s | **measured_fps** | 成功/失败 | 单帧延迟中位/最大 s | 时间线事件 | 风险帧类型分布 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CommandCode DS V4.1 Flash | 8 | 24 | 23.029 | 0.546 | **1.042** | 24/0 | 7.11 / 9.23 | 20 | flammable 4 · packaging 4 · reagent 8 · spill 4 |
| CommandCode DS V4.1 Flash | 12 | 24 | 19.247 | 0.597 | **1.247** | 24/0 | 7.46 / 10.04 | 21 | flammable 4 · packaging 6 · reagent 12 · spill 4 |
| CommandCode DS V4.1 Flash | 12 | 60 | 35.834 | 0.958 | **1.674** | 60/0 | 6.48 / 9.65 | 46 | flammable 10 · packaging 9 · reagent 32 · spill 10 |
| 智谱 glm-4v-flash | 8 | 24 | 39.694 | 0.512 | **0.605** | 24/0 | 7.35 / 32.17 | 24 | flammable 6 · packaging 13 · reagent 9 · spill 7 |

口径与读法：

- `measured_fps = 采样帧数 / 墙钟秒`，**墙钟含抽帧与写盘**（抽帧约占 0.5–1.0s）；`measured_fps_analyze` 只算模型阶段（60 帧那次 1.72）。
- `sample_coverage_fps = 帧数 / 视频时长`，60s 那次 = **1.000**，即视频每一秒都被分析过——这正是「至少 1 帧/秒」的语义；`measured_fps ≥ 1.0` 是吞吐能否跟上的另一件事。
- 60 帧那次反而更快（1.674 > 1.247 > 1.042）：TLS 建连/预热在更多帧上摊薄；也能看出 24 帧小样本对吞吐的估计偏保守。
- 8 并发 24 帧 1.042 FPS **刚过线**，与 r831/r833「DS latest 8 并发约 1.0 FPS」的旧实测一致；要留余量就上 12。
- 智谱 `glm-4v-flash`（免费档）：成功 24/24，但最大延迟 32s（撞 1302 限流后退避重试），置信度几乎全是 0、24 帧里 22 帧判 yes——**不能当引擎**，与 `docs/MODEL_ACCESS_r873.md` 里 glm-4v 权重 0.0000 的结论一致。
- 演示视频里 6 张源图轮流出现，模型结论跟着画面走：t=0/6 是 flammable_01 → `flammable_near_heat`；t=5/11 是 spill_02 → `spill_or_obstruction`；t=4 是 reagent_02 → `reagent_management`；food_03 / ppe_coat_02 不出 core 风险，而 gap 类型以 `review_needed=gap_food_or_drink_observed`（4 次）留痕。**逐秒对齐率 9/16**，但这只是「有没有跟着画面动」的抽查，不是准确率（无标注 GT）。

磁盘：896 长边、q=88 的帧约 **47 KB/帧**，60 帧 2.8 MB；120 帧上限约 5.6 MB/片（可由调用方清理）。

成本（客户端未回传 usage，按同 prompt 单帧 probe 的 token 量估算）：DS V4.1 Flash 约 **3054 输入 + 600 输出 token/帧** → 24 帧 ≈ 7.3 万输入 / 1.4 万输出，60 帧 ≈ 18.3 万 / 3.6 万。智谱免费档约 3373 + 255 token/帧，免费但慢。按当前用量，一条 2 分钟长片（120 帧）约 37 万输入 token。

## 6. 失败与边界处理（已测）

| 场景 | 行为 | 测试 |
| --- | --- | --- |
| 单帧超时/429/坏 JSON | 该帧 `status=error` + `error` 文本，其余帧照常出结论，全片不中断；`frames_failed` 计数 | `test_single_frame_failure_does_not_abort` |
| 失败帧夹在两段风险之间 | 时间线**强制断开**，不许拼成「持续风险」 | `test_timeline_split_by_failed_frame` |
| 超过 `max_frames` | 只分析前 N 帧，`meta.truncated=true`、`expected_frames` 写明 | `test_sample_frames_truncates_and_reports` |
| 视频 24.0s 正好取满 | 不再误标截断（曾把 24 个点算成 25 个，已修） | `test_sample_frames_one_per_second` |
| 无 Key / `--mock` | 帧状态统一写 `simulated`，`meta.simulated=true`，CLI 打印告警 | `test_mock_llm_marks_simulated`、`test_cli_mock_end_to_end` |
| 损坏/非视频文件 | `ValueError`/`FileNotFoundError`，CLI 退出码 1 | `test_sample_frames_rejects_broken_file` |
| gap/未知类型混进结论 | gap 类型只进 `gap_types`，未知类型进 `unknown_types`，都不进 `risk_types`/时间线 | `test_normalize_keeps_core_and_quarantines_gap_and_unknown` |

单测 20 项全过（fake llm，不烧钱不联网）：`.venv\Scripts\python.exe -m pytest tests\test_video_analyzer_r876.py -q` → **20 passed**。

## 7. 局限（不要据此声称的）

1. **只测了合成视频**：24s/60s、640×640、每 1 秒换图，不是实验室真实长视频；真实监控画面有运动模糊、横移、广角小目标，延迟和召回都可能变差。没有做真实长片（>10 分钟）测试。
2. **没有标注 GT**：本报告所有「风险类型分布」「对齐率」都是**行为观测**，不是准确率。风险判定质量仍以 r816/r873 的图片级评测为准，视频链路没有自己的黄金集。
3. **帧率语义**：`fps=1.0` 保证每秒 1 帧被分析，但**不保证不漏**——0.5 秒的瞬时事件可能落在两帧之间。要更密就 `--fps 2`（成本翻倍）。
4. **时间线是采样粒度**：`covered_s = 末帧-首帧+采样间隔`，单帧事件也写 1s 覆盖；中间有一帧没报同类风险就会拆成两个事件（这是刻意的，间隔本身是信息）。
5. **两档模型差距大**：8 并发只是刚好 1.04 FPS；智谱免费档 0.6 FPS 且输出质量差。1 FPS 达标依赖 CommandCode DS latest 这个档位，换到更慢/限流更严的端点会掉。
6. **成本未精确计量**：`llm.py` 客户端不返回 usage，报告里是 probe 估算；真实账单可能有 ±20% 偏差。
7. **未接线**：`server.py` / `ui/index.html` 没改，所以「用户上传后自动跑」这条链路本轮**还不通**；本模块只保证 CLI/API 可用。

## 8. 下一步（接线，属于别的 agent 的改动面）

1. `pipeline.py`：video 分支在 `max_video_frames > 4`（或新增 `video_analysis_mode="timeline"`）时改调 `analyze_video`，把 `timeline` 并进现有 findings（`time_range` 字段正好能填 `start_t–end_t`）。
2. `server.py`：上传接口落盘到临时目录 → `analyze_video(workers=8, max_frames=120)` → 返回 `meta+frames+timeline+summary`；注意上传大视频要有超时/取消。
3. `ui/index.html`：把 `timeline` 画成条形时间轴，帧级 `error` 显示为「该秒未分析」而不是「无风险」；`simulated=true` 时必须显著提示。

## 9. 复现

```bash
cd D:\XHHinfo\projects\lab-safety-agent-v0.1
.venv\Scripts\python.exe tmp\make_demo_video_r876.py 60       # 生成 60s 演示视频（参数=秒数）
.venv\Scripts\python.exe -m pytest tests\test_video_analyzer_r876.py -q

$env:COMMANDCODE_API_KEY = [Environment]::GetEnvironmentVariable("COMMANDCODE_API_KEY","User")
.venv\Scripts\python.exe scripts\video_analyze_r876.py --video tmp\video_r876_demo_60s.mp4 ^
  --fps 1 --workers 12 --max-frames 60 --require-1fps ^
  --base-url https://api.commandcode.ai/provider/v1 --model deepseek/deepseek-v4.1-flash ^
  --api-key-env COMMANDCODE_API_KEY --image-format data_uri --reasoning-effort off ^
  --out reports\fusion\qa\video_analysis_r876_cc_w12_60s.json --frames-dir tmp\video_r876_frames_cc_w12_60s
```

产物：
- 代码 `src/video_analyzer_r876.py`、CLI `scripts/video_analyze_r876.py`、测试 `tests/test_video_analyzer_r876.py`
- 实测结果 `reports/fusion/qa/video_analysis_r876_{cc_w8,cc_w12,cc_w12_60s,zhipu_w8}.json`
- prompt 指纹：`prompt_v31_blind_only_r816.md`，5394 字符，`sha256_16=2438252da66c7c47`（正文一字未改，只在首尾加了「这是第 i/n 帧、t=xx s」的任务说明）
