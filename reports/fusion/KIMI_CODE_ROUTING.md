# Kimi Code routing check (2026-12-18)

- `KIMI_CODE_API_KEY` (user env) verified with `GET https://api.kimi.com/coding/v1/models` → 200.
- Available Kimi Code model ids: `kimi-for-coding`, `kimi-for-coding-highspeed`, `k3`, `k3-256k`, **`k3.1-pro`**, `k3.1-pro-highspeed`.
- Direct `POST https://api.kimi.com/coding/v1/chat/completions` with model `kimi-for-coding` is verified working; vision inputs work for blind_v2 adjudication (105/105). `temperature` must be 0.6; otherwise HTTP 400. `reasoning_effort: none` works with low/no reasoning tokens.
- DSH desktop `cordis.patch.yml` currently defines only provider `kimi` (baseURL api.moonshot.cn, apiKeyEnv MOONSHOT_API_KEY), not `kimicode`. We did not edit live DSH config to avoid a hot-reload/restart risk.
- 14:00 switch fallback: use direct Kimi Code API for independent review and subagent prompts; tell user the DSH `model_control` provider is not registered. Do not claim the main DSH model was switched to Kimi Code unless verified.
