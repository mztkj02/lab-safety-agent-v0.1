# r899 screenshot helper: repo code (HEAD, incl. r19 fixes) on the existing isolated copy's data.
import argparse
import pathlib
import sys

REPO = pathlib.Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
COPY = pathlib.Path(r"D:\XHHinfo\tmp\gui_human_e2e_r897_20261222124854")

# Never let llm.py's import-time load_env_file() read the repo-root .env.
_orig_exists = pathlib.Path.exists
_repo_env = (REPO / ".env").resolve()


def _guarded_exists(self):
    try:
        if self.resolve() == _repo_env:
            return False
    except Exception:
        pass
    return _orig_exists(self)


pathlib.Path.exists = _guarded_exists
sys.path.insert(0, str(REPO / "app"))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO))

from app.server import create_app  # noqa: E402
from flask import send_from_directory  # noqa: E402

pathlib.Path.exists = _orig_exists

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, required=True)
args = ap.parse_args()

app = create_app(COPY)
# r19 UI/API live in repo HEAD; data (profiles/report) stays in the isolated copy.
_ui_dir = REPO / "ui"


def _index():
    return send_from_directory(_ui_dir, "index.html")


def _static_files(filename):
    return send_from_directory(_ui_dir, filename)


app.view_functions["index"] = _index
if "static_files" in app.view_functions:
    app.view_functions["static_files"] = _static_files

print("R899_SERVE project_root=%s ui=%s views=%s" % (COPY, _ui_dir, sorted(app.view_functions)[:8]), flush=True)
app.run(host="127.0.0.1", port=args.port, debug=False, threaded=True, use_reloader=False)
