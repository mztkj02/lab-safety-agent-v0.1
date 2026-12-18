# GUI mobile smoke (2026-12-18)

- Tool: headless Edge via CDP `Emulation.setDeviceMetricsOverride` (390x844, deviceScaleFactor=1, mobile=true).
- Result: `{"iw":390,"innerHeight":844,"sw":390,"bsw":390,"over":[],"inner":[]}`
- `over=[]`: no body element extends beyond innerWidth.
- `inner=[]`: no element has scrollWidth > clientWidth.
- Reproduce: bundled Node `scripts/gui_mobile_smoke.mjs` (requires local Edge).
- Note: plain `--window-size=390` headless reported innerWidth=492 (scaling), so that measurement was discarded.
