# Teammate GUI merge (2026-12-18 15:30-ish)

- Source: `origin/GUI` commit `65c90c2` — "feat(gui): 重做 LabScope 分析工作台，修复上传校验和事件复核筛选".
- Parent = our `1218noon` HEAD `51d1188`; fast-forward merge, no conflicts.
- Files: `ui/index.html` (+1344 lines changed region; +995/-349), six new example PNGs under `ui/examples/` (flammable_01, food_03, obstruction_01, ppe_coat_02, reagent_02, spill_02).
- No backend/rule changes in the GUI commit.
- Validation after merge: `tests/test_gui.py` 8 passed, Node `--check` on extracted script exit 0, full suite 850 passed / 2 xfailed.
- Mobile CDP 390x844: `innerWidth=390`, documentElement/body scrollWidth=390, `over=[]` (no page-level overflow). `inner` list has two intentionally scrollable/visually-hidden nodes (`DIV 359>253`, `SPAN.visually-hidden 70>1`) — not page overflow.
- Pushed to `origin/1218noon`; later docs snapshots follow.
