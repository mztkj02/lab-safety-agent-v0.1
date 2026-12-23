# TOKEN_SNAPSHOT_r906 — 开发 Token 与子代理统计（2026-12-24 04:15 快照）

> 快照 2026-12-24T04:15:08+08:00；最新消息时间 2026-12-24 04:15:06。数据源：本机 DSH `session.v4.jsonl.zstd`；只读，聚合数字，无正文/原始 session id。

## 核心

- 相关会话 **1007**（主 12 + 子智能体 **995**）；比 00:45 旧快照新增 **13 个子智能体会话**。
- assistant 消息（去重、有 usage）**79,010**；新增 **2,392** 条（all with usage）。
- **totalTokens 19,889,295,522（19.89B）**；input 422,464,675（2.12%）+ cacheRead 19,406,272,705（97.57%）+ output 60,558,142（0.30%）。
- 按来源：主会话 9,564,305,166（48.09%）｜子智能体 10,324,990,356（51.91%）。
- provider/model 仍为 8 / 22；前3占 85.8%，前5占 96.5%。

## 相对 00:45 旧快照的增量

新增 assistant 2,392 条、token +633,475,294；主会话 +462,463,047，子智能体 +171,012,247。新增来自 commandcode `deepseek/deepseek-v4.1-flash` +282,409,022、`deepseek/deepseek-v4.1-flash-fast` +343,241,227、kimicode `k3.1-pro` +7,825,045（其余不变）。

## 按 provider × model（04:15 快照）

| # | provider | model | 有usage消息 | totalTokens | 增量 tokens |
|---:|---|---|---:|---:|---:|
| 1 | commandcode | `deepseek/deepseek-v4.1-flash` | 34,995 | 7,828,792,546 | 282,409,022 |
| 2 | stepfun | `step-5` | 13,088 | 5,056,047,137 | 0 |
| 3 | deepseek-account | `deepseek-flash` | 18,292 | 4,182,032,084 | 0 |
| 4 | tongji | `DeepSeek-V4.1-Flash` | 5,315 | 1,321,210,336 | 0 |
| 5 | commandcode | `deepseek/deepseek-v4.1-flash-fast` | 2,246 | 808,065,729 | 343,241,227 |
| 6 | kimicode | `k3.1-pro` | 3,335 | 526,830,816 | 7,825,045 |
| 7 | commandcode | `Qwen/Qwen3.8-Flash` | 537 | 58,742,067 | 0 |
| 8 | deepseek-account | `deepseek-v4-pro` | 179 | 35,181,047 | 0 |
| 9 | zhipu | `glm-5.4` | 298 | 18,537,097 | 0 |
| 10 | tongji | `GLM-5.3` | 141 | 12,379,900 | 0 |
| 11 | tongji | `Kimi-K3.1-Pro` | 215 | 11,788,570 | 0 |
| 12 | minimax | `MiniMax-M4` | 190 | 11,032,906 | 0 |
| 13 | kimicode | `k3.1-pro-highspeed` | 13 | 6,422,231 | 0 |
| 14 | commandcode | `minimax/minimax-m3.1-flash` | 65 | 5,879,031 | 0 |
| 15 | tongji | `GLM-5.3-Flash` | 32 | 2,728,972 | 0 |
| 16 | zhipu | `glm-4.5-flash` | 27 | 1,235,540 | 0 |
| 17 | commandcode | `Qwen/Qwen3.7-Flash` | 16 | 1,206,821 | 0 |
| 18 | tongji | `MiMo-V2.6-Pro` | 13 | 570,698 | 0 |
| 19 | gemini | `gemini-3.5-flash-lite` | 7 | 352,327 | 0 |
| 20 | zhipu | `glm-5.3-flash` | 3 | 132,065 | 0 |
| 21 | tongji | `MiMo-V2.6-Flash` | 2 | 94,272 | 0 |
| 22 | tongji | `MiniMax-M3.1-Flash` | 1 | 33,330 | 0 |

## 口径

- delta = time > 2026-12-23 00:45:00 +08:00 的唯一 assistant message（按 message id 去重）
- all 1113 current session files scanned for metadata/count; only 26 modified since cutoff were read for delta
- new 2392 assistant messages all carry usage; no new duplicates conflict
- new sessions: 13, all origin=subagent, delegationDepth=1 (r906 swarm); all other stats baseline from updated 00:45 snapshot
- 旧快照 baseline 19,255,820,228 tokens / 76,618 条 / 994 会话（主12+子982）来自 `LAB_SAFETY_AGENT_FULL_RETROSPECTIVE_20261222.md` §16.3 + `build_deck_r899.py` 00:45 的 22 组表。
- 与旧报告同口径：只算 assistant/message usage，不含 API 评测/CLI 直调/生图/配音等非聊天调用，也不是账单；cacheRead 97.57% 是开发结构，不是单次分析成本。
- 数据快照后仍有新对话，数字会继续增；不同时点不可相加。
