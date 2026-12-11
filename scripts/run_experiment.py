"""一键跑通课题要求的三组对比实验。

对应课程要求：“建议比较：基础识别系统 / 加入多智能体与工具调用的系统 / 两轮自进化后的系统”，
并报告精确率、召回率、误报与漏报、处理时间和调用成本。

用法：
    # 只跑前两组
    python scripts/run_experiment.py --groups base,multi

    # 完整三组：先在开发集上完成两轮自进化，再在测试集上评第三组
    python scripts/run_experiment.py --groups base,multi,evolved --auto-evolve --rounds 2

    # 标注文件换位置了也可以显式指定
    python scripts/run_experiment.py --labels data/web_labels_test.csv \
        --dev-labels data/web_labels_dev.csv

注意：
- 自进化只使用开发集（--dev-labels），测试集绝不参与策略更新或案例记忆，符合课程要求。
- 输出目录下会生成 comparison.md 与 comparison.json，可直接放进项目报告。
"""

import argparse
import csv
import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from evaluate import (  # noqa: E402
    POSITIVE_STATUSES,
    _iter_report_files,
    evaluate_run,
    load_costs,
    load_labels,
    load_predictions,
    normalize_sample_id,
    render_markdown,
)
from llm import describe_backend, get_llm  # noqa: E402
from pipeline import SafetyAnalysisPipeline  # noqa: E402
from self_evolution import (  # noqa: E402
    list_versions,
    promote_strategy,
    propose_strategy_version,
    record_gate_decision,
)
from tools import CaseMemory  # noqa: E402
from ensemble_reports import merge as merge_ensemble  # noqa: E402

CURRENT_STRATEGY = PROJECT_ROOT / "configs" / "strategy_current.json"
KEY_PACKAGES = (
    "flask", "opencv-python", "pillow", "onnxruntime", "rapidocr-onnxruntime",
    "pytest", "numpy", "torch", "ultralytics",
)


def read_samples(labels_path: Path) -> List[Dict[str, str]]:
    rows = []
    with labels_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("file_path"):
                rows.append(row)
    return rows



def _rel_to_project(path: Path) -> str:
    """策略路径统一成相对项目根的字符串；相对路径/绝对路径都能处理。"""
    resolved = (PROJECT_ROOT / path).resolve() if not path.is_absolute() else path.resolve()
    try:
        return str(resolved.relative_to(PROJECT_ROOT.resolve()))
    except ValueError:
        return str(resolved)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _project_path(path: Path) -> Path:
    path = Path(path)
    return path if path.is_absolute() else PROJECT_ROOT / path


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_record(path: Path) -> Dict:
    """Hash one provenance file; missing/unreadable files must not stop a run."""
    path = _project_path(path)
    record = {"status": "ok", "size_bytes": None, "sha256": None}
    try:
        record["size_bytes"] = path.stat().st_size
        record["sha256"] = _sha256_file(path)
    except FileNotFoundError:
        record["status"] = "missing"
    except IsADirectoryError:
        record["status"] = "not_a_file"
    except OSError as exc:
        record["status"] = "error"
        record["error"] = f"{type(exc).__name__}: {exc}"
    return record


def _file_records(paths) -> Dict[str, Dict]:
    records = {}
    for path in paths:
        path = _project_path(path)
        records[_rel_to_project(path)] = _file_record(path)
    return dict(sorted(records.items()))


def _weight_paths() -> List[Path]:
    paths = [
        Path(os.getenv("SAFETY_LAB_YOLO_WEIGHTS") or PROJECT_ROOT / "models" / "lab_items_yolo.pt"),
        Path(os.getenv("SAFETY_CHEM_PHASE_WEIGHTS") or PROJECT_ROOT / "models" / "heinsight_chemical.pt"),
        Path(os.getenv("SAFETY_YOLO_ONNX") or PROJECT_ROOT / "vision" / "models" / "yolov8n.onnx"),
    ]
    for env_name in ("SAFETY_YOLO_WEIGHTS", "SAFETY_PPE_ZOOM_WEIGHTS"):
        value = os.getenv(env_name)
        if value:
            paths.append(Path(value))
    default_yolo = Path(r"D:\XHHinfo\relate-sandbox\weights\yolo26m.pt")
    if default_yolo.is_file():
        paths.append(default_yolo)
    return paths


def _data_paths(samples: List[Dict[str, str]], labels_path: Optional[Path]) -> List[Path]:
    paths = [labels_path] if labels_path else []
    for row in samples:
        if row.get("file_path"):
            paths.append(Path(row["file_path"]))
    return paths


def _config_paths(strategy_path: Path) -> List[Path]:
    paths = [strategy_path]
    paths.extend(sorted((PROJECT_ROOT / "configs").glob("policy*.json")))
    paths.extend([
        PROJECT_ROOT / "configs" / "llm_config.json",
        PROJECT_ROOT / "configs" / "reagent_compatibility.json",
        PROJECT_ROOT / "configs" / "model_zoo.json",
        PROJECT_ROOT / "rules" / "lab_safety_rules.json",
        PROJECT_ROOT / "models" / "lab_items_yolo.thresholds.json",
    ])
    return paths


def _package_versions() -> Dict[str, Optional[str]]:
    versions = {}
    for name in KEY_PACKAGES:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    return versions


def _run_git(args: List[str], timeout: int = 3) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return subprocess.run(
        ["git", *args], cwd=PROJECT_ROOT, capture_output=True,
        timeout=timeout, env=env, check=False,
    )


def _git_provenance(no_git: bool = False) -> Dict:
    result = {
        "status": "disabled" if no_git else "unavailable",
        "commit": "",
        "dirty": None,
        "diff_sha256": None,
        "diff_bytes": None,
        "status_output": [],
        "reason": "disabled by --no-git" if no_git else None,
    }
    if no_git:
        return result

    try:
        inside = _run_git(["rev-parse", "--is-inside-work-tree"], timeout=2)
    except (OSError, subprocess.SubprocessError) as exc:
        result["reason"] = f"{type(exc).__name__}: {exc}"
        return result
    if inside.returncode != 0 or inside.stdout.strip() != b"true":
        result["reason"] = "not a git working tree"
        return result

    result["status"] = "ok"
    try:
        commit = _run_git(["rev-parse", "HEAD"])
        if commit.returncode == 0:
            result["commit"] = commit.stdout.decode("utf-8", errors="replace").strip()
        else:
            result["status"] = "partial"
            result["reason"] = "HEAD is unavailable"
    except (OSError, subprocess.SubprocessError) as exc:
        result["status"] = "partial"
        result["reason"] = f"{type(exc).__name__}: {exc}"

    diff_bytes = None
    try:
        diff = _run_git([
            "diff", "--binary", "--full-index", "--no-ext-diff", "--no-textconv", "--no-color", "HEAD",
        ])
        if diff.returncode == 0:
            diff_bytes = diff.stdout
            result["diff_sha256"] = hashlib.sha256(diff_bytes).hexdigest()
            result["diff_bytes"] = len(diff_bytes)
        else:
            result["status"] = "partial"
            result["reason"] = "git diff failed"
    except (OSError, subprocess.SubprocessError) as exc:
        result["status"] = "partial"
        result["reason"] = f"{type(exc).__name__}: {exc}"

    status_bytes = None
    try:
        status = _run_git(["status", "--porcelain=v1", "--untracked-files=normal"])
        if status.returncode == 0:
            status_bytes = status.stdout
            result["status_output"] = status_bytes.decode("utf-8", errors="replace").splitlines()
        else:
            result["status"] = "partial"
            result["reason"] = "git status failed"
    except (OSError, subprocess.SubprocessError) as exc:
        result["status"] = "partial"
        result["reason"] = f"{type(exc).__name__}: {exc}"

    dirty_flags = []
    if diff_bytes is not None:
        dirty_flags.append(bool(diff_bytes))
    if status_bytes is not None:
        dirty_flags.append(bool(status_bytes))
    result["dirty"] = any(dirty_flags) if dirty_flags else None
    return result


def run_group(
    name: str,
    samples: List[Dict[str, str]],
    out_dir: Path,
    mock: bool,
    analysis_mode: str,
    sleep: float = 0.0,
    resume: bool = False,
    ablation: Optional[Dict[str, bool]] = None,
    strategy_path: Optional[Path] = None,
    workers: int = 1,
    labels_path: Optional[Path] = None,
    no_git: bool = False,
) -> Dict[str, int]:
    """跑一组样本。

    `resume=True` 时不清空目录、跳过已有报告的样本——真实模型跑 80 张要几十分钟，
    中途断线（429、断网、手滑 Ctrl+C）后不该从头再来。

    `ablation` 用于关掉某个关键功能做对比（课程要求的消融实验）。
    `strategy_path` 用于指定策略版本 —— 消融必须和参照组用同一份策略才可比。
    """
    started_at = _utc_now()
    if out_dir.exists() and not resume:
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    def make_pipeline() -> SafetyAnalysisPipeline:
        # 并发时每个线程一个实例：Pipeline 内部有计数器与工具日志句柄，共享会串账。
        return SafetyAnalysisPipeline(
            PROJECT_ROOT, strategy_path or CURRENT_STRATEGY, force_mock=mock,
            analysis_mode=analysis_mode, ablation=ablation,
        )

    pipeline = make_pipeline()
    workers = max(1, int(workers))
    print(f"\n--- 运行实验组：{name}（{len(samples)} 个样本，模式 {analysis_mode}"
          + (f"，并发 {workers}" if workers > 1 else "") + "）---")

    done = skipped = 0
    failures: List[str] = []
    started = time.time()

    if workers > 1:
        # 并发只对「一批样本」有意义：真实模型单次 3~5 秒，串行 43 个约 10 分钟；
        # 4 路并发能压到 3 分钟以内。写目录互不重叠，报告各自落盘。
        import threading
        from concurrent.futures import ThreadPoolExecutor

        lock = threading.Lock()
        local = threading.local()
        counter = {"done": 0}

        def run_one(idx_row):
            idx, row = idx_row
            sample_id = row.get("sample_id") or Path(row["file_path"]).stem
            report_stem = normalize_sample_id(sample_id)
            report_path = out_dir / f"{report_stem}_report.json"
            if resume and report_path.exists():
                with lock:
                    counter["done"] += 1
                return ("skipped", sample_id)
            input_path = PROJECT_ROOT / row["file_path"]
            if not input_path.exists():
                return ("missing", row["file_path"])
            pipe = getattr(local, "pipeline", None)
            if pipe is None:
                pipe = local.pipeline = make_pipeline()
            try:
                pipe.analyze(input_path, row.get("scene") or "chemistry_lab", out_dir)
            except Exception as err:  # noqa: BLE001
                return ("failed", f"{input_path.name}：{err}")
            with lock:
                counter["done"] += 1
                elapsed = time.time() - started
                d = counter["done"]
                eta = (elapsed / d) * (len(samples) - idx) if d else 0
                print(f"  [{idx}/{len(samples)}] {input_path.name}"
                      f"  (已用 {elapsed/60:.1f} min，预计还需 {eta/60:.1f} min)")
            return ("ok", sample_id)

        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(run_one, list(enumerate(samples, 1))))

        for status, info in results:
            if status == "skipped":
                skipped += 1
            elif status in ("failed", "missing"):
                failures.append(info)
        done = counter["done"] - skipped
        print(f"  完成 {done} 个（其中续跑跳过 {skipped} 个），失败 {len(failures)} 个")
        write_run_manifest(
            out_dir, name, samples, mock, strategy_path,
            started_at=started_at, labels_path=labels_path, no_git=no_git,
        )
        return {"done": done, "skipped": skipped, "failed": len(failures)}

    for idx, row in enumerate(samples, 1):
        sample_id = row.get("sample_id") or Path(row["file_path"]).stem
        # 报告名用的是输入文件名的 stem，而标注里的 sample_id 可能带 `web_` 前缀。
        # 早前直接用 sample_id 拼路径：41 个开发集样本里有 17 个永远读不到自己的报告，
        # 于是「自动纠错」少了 41% 的素材，--resume 对 83% 的样本也失效（白烧额度）。
        report_stem = normalize_sample_id(sample_id)
        report_path = out_dir / f"{report_stem}_report.json"

        if resume and report_path.exists():
            done += 1
            skipped += 1
            continue

        input_path = PROJECT_ROOT / row["file_path"]
        if not input_path.exists():
            print(f"  [{idx}/{len(samples)}] 跳过（文件不存在）：{row['file_path']}")
            failures.append(row["file_path"])
            continue

        try:
            pipeline.analyze(input_path, row.get("scene") or "chemistry_lab", out_dir)
        except KeyboardInterrupt:
            print(f"\n  已中断。已完成的 {done} 个样本可直接用 `--resume` 续跑。")
            raise
        except Exception as err:  # noqa: BLE001
            print(f"  [{idx}/{len(samples)}] 失败 {input_path.name}：{err}")
            failures.append(input_path.name)
        else:
            done += 1
            elapsed = time.time() - started
            # 估算剩余时间：真跑 80 张时，能不能去吃饭全看这个数字
            eta = (elapsed / done) * (len(samples) - idx) if done else 0
            print(f"  [{idx}/{len(samples)}] {input_path.name}"
                  f"  (已用 {elapsed/60:.1f} min，预计还需 {eta/60:.1f} min)")

        if sleep > 0 and idx < len(samples):
            time.sleep(sleep)

    print(f"  完成 {done} 个（其中续跑跳过 {skipped} 个），失败 {len(failures)} 个")
    write_run_manifest(
        out_dir, name, samples, mock, strategy_path,
        started_at=started_at, labels_path=labels_path, no_git=no_git,
    )
    return {"done": done, "skipped": skipped, "failed": len(failures)}



def _dev_metrics(samples: List[Dict[str, str]], reports_dir: Path,
                 dev_labels_path: Path) -> Dict:
    """在开发集报告上算一次指标（闸门与报告共用同一套口径）。"""
    labels = load_labels(dev_labels_path)
    return evaluate_run(labels, load_predictions(reports_dir), load_costs(reports_dir))



def run_group_ensemble(
    name: str,
    samples: List[Dict[str, str]],
    out_dir: Path,
    mock: bool,
    analysis_mode: str,
    repeats: int,
    k: int,
    **kwargs,
) -> None:
    """同一组样本重复跑 `repeats` 次，按风险类型投票（>=k 次才保留）写到 out_dir。

    误报在重复跑之间不稳定（同一张正常图这次报、下次不报），真阳性相对稳定，
    一致投票主要削掉误报：3 次一致投票把测试集误报从 20.9% 压到 7.0%（F1 0.489）。
    代价是调用与耗时 ×repeats。
    """
    if repeats <= 1:
        run_group(name, samples, out_dir, mock, analysis_mode, **kwargs)
        return
    started_at = _utc_now()
    staging = out_dir.parent / f"_{out_dir.name}_runs"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True, exist_ok=True)
    for index in range(repeats):
        print(f"\n=== {name}：第 {index + 1}/{repeats} 次运行（投票用）===")
        run_group(name, samples, staging / f"r{index + 1}", mock, analysis_mode, **kwargs)
    merged = merge_ensemble([staging / f"r{i + 1}" for i in range(repeats)], k, out_dir)
    write_run_manifest(
        out_dir, name, samples, mock, kwargs.get("strategy_path"),
        started_at=started_at, labels_path=kwargs.get("labels_path"),
        no_git=kwargs.get("no_git", False),
    )
    print(f"{name}：{repeats} 次运行合并（{k} 票通过），写出 {merged} 个样本 -> {out_dir}")


def write_run_manifest(out_dir: Path, name: str, samples: List[Dict[str, str]],
                       mock: bool, strategy_path: Optional[Path] = None,
                       started_at: Optional[str] = None,
                       labels_path: Optional[Path] = None,
                       no_git: bool = False) -> Path:
    """给每次运行留一份可追溯的清单。

    报告目录一旦丢失，数字就再也无法复算——这是本项目最容易被追问的一点。
    manifest 记下：什么时候跑的、什么模型、哪个策略、哪些样本、代码是哪一版。
    """
    from llm import describe_backend

    started_at = started_at or _utc_now()
    try:
        backend = describe_backend()
    except Exception:  # noqa: BLE001
        backend = {}
    strategy_file = _project_path(strategy_path or CURRENT_STRATEGY)
    try:
        strategy = json.loads(strategy_file.read_text(encoding="utf-8"))
        if not isinstance(strategy, dict):
            strategy = {}
    except (OSError, ValueError):
        strategy = {}

    config_files = _file_records(_config_paths(strategy_file))
    strategy_key = _rel_to_project(strategy_file)
    data_files = _file_records(_data_paths(samples, labels_path))
    weights = _file_records(_weight_paths())
    git = _git_provenance(no_git=no_git)
    package_versions = _package_versions()
    ended_at = _utc_now()
    report_files = sorted(p.name for p in out_dir.glob("*_report.json"))
    payload = {
        "group": name,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "started_at": started_at,
        "ended_at": ended_at,
        "git_commit": git["commit"],
        "git_diff_sha256": git["diff_sha256"],
        "git": git,
        "mode": "mock" if mock else "api",
        "backend": {k: v for k, v in backend.items() if k != "api_key"},
        "strategy_version": strategy.get("version"),
        "strategy_path": strategy_key,
        "strategy_sha256": config_files.get(strategy_key, {}).get("sha256"),
        "config_files": config_files,
        "data_files": data_files,
        "weights": weights,
        "python_version": platform.python_version(),
        "package_versions": package_versions,
        "sample_count": len(samples),
        "report_count": len(report_files),
        "sample_ids": [normalize_sample_id(r.get("sample_id") or Path(r["file_path"]).stem)
                       for r in samples],
        "reports": report_files,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "run_manifest.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def auto_evolve(samples: List[Dict[str, str]], rounds: int, mock: bool, work_dir: Path,
                sleep: float = 0.0, resume: bool = False, workers: int = 1,
                dev_labels_path: Optional[Path] = None,
                gate: bool = True, gate_margin: float = 0.02, gate_fpr_margin: float = 0.02,
                reviewer: str = "", gate_miss_margin: float = 0.02,
                gate_abs_target: float = 0.0, no_git: bool = False) -> None:
    """在开发集上完成若干轮「纠错 -> 提案 -> 开发集验证 -> 晋升/拒绝」。

    与早前的区别：**提案不再自动晋升**。候选策略要先在开发集上跑一遍，
    macro F1 提升（>= gate_margin）才允许写入当前策略；否则记为
    `rejected_by_dev_gate` 并保留原版本——这正是 v0.4 把 F1 从 0.500 拉低到
    0.397 却照样生效的那个漏洞。

    默认 `gate_margin=0.02`：同一配置连跑两次，macro F1 实测能差 0.03~0.11，
    门槛设 0 等于把纯噪声当成「进化有效」，候选版本会靠运气晋升。

    闸门有四道，缺一不可：
    1. macro F1 不降（`gate_margin`）；
    2. 误报样本率不升（`gate_fpr_margin`）；
    3. 漏报率不升（`gate_miss_margin`）——只看 F1 时，模型可以拿漏报换误报，
       F1 看着涨、实际更危险；
    4. 可选的绝对目标（`gate_abs_target` > 0 时要求误报率与漏报率都低于它），
       让「课题达标（都 <10%）」这件事真正写进代码，而不是只写在文档里。
    """
    memory = CaseMemory(PROJECT_ROOT / "memory" / "cases.json")
    for round_no in range(1, rounds + 1):
        pre_dir = work_dir / f"dev_round{round_no}_pre"
        run_group(f"开发集第 {round_no} 轮（进化前）", samples, pre_dir, mock, "multi_agent",
                  sleep=sleep, resume=resume, strategy_path=CURRENT_STRATEGY, workers=workers,
                  labels_path=dev_labels_path, no_git=no_git)
        before = (_dev_metrics(samples, pre_dir, dev_labels_path)
                  if dev_labels_path else {})

        new_cases = _collect_cases_from_predictions(samples, pre_dir)
        for case in new_cases:
            memory.add_case(case)
        print(f"  第 {round_no} 轮：从开发集自动生成 {len(new_cases)} 条纠错案例")

        draft = propose_strategy_version(
            PROJECT_ROOT, CURRENT_STRATEGY,
            f"第 {round_no} 轮自进化：修正开发集上暴露的误报与漏报",
            llm=get_llm(force_mock=mock),
        )
        data = json.loads(draft.read_text(encoding="utf-8"))
        version = data["version"]
        latest = (data.get("change_log") or [{}])[-1]
        print(f"  候选策略 {version}（提案来源：{latest.get('proposal_source')}）")
        for change in latest.get("changes", []):
            print(f"    - {change}")

        accepted, after = True, before
        if gate and dev_labels_path:
            post_dir = work_dir / f"dev_round{round_no}_post"
            run_group(f"开发集第 {round_no} 轮（候选策略 {version}）", samples, post_dir,
                      mock, "multi_agent", sleep=sleep, resume=resume,
                      strategy_path=draft, workers=workers,
                      labels_path=dev_labels_path, no_git=no_git)
            after = _dev_metrics(samples, post_dir, dev_labels_path)
            # 失败样本留档：闸门拒绝时只有 F1 差额说不清错在哪，失败样本能直接指向具体图片。
            # 读取口径与 _collect_cases_from_predictions 一致（共用 _iter_report_predictions）。
            failed_samples = _collect_failed_samples(samples, post_dir)
            before_f1 = before.get("macro", {}).get("f1", 0.0)
            after_f1 = after.get("macro", {}).get("f1", 0.0)
            before_fpr = before.get("false_positive_rate", 0.0)
            after_fpr = after.get("false_positive_rate", 0.0)
            before_miss = before.get("miss_rate", 0.0)
            after_miss = after.get("miss_rate", 0.0)
            # 四道门：F1 不能降、误报不能升、漏报不能升，达标时还要看绝对水平。
            # 只看 F1 时进化会拿漏报换误报，指标好看但更危险（v0.4 就是这么退步的）。
            f1_ok = after_f1 >= before_f1 + gate_margin
            fpr_ok = after_fpr <= before_fpr + gate_fpr_margin
            miss_ok = after_miss <= before_miss + gate_miss_margin
            abs_ok = True
            if gate_abs_target > 0:
                abs_ok = after_fpr < gate_abs_target and after_miss < gate_abs_target
            accepted = f1_ok and fpr_ok and miss_ok and abs_ok
            print(f"  开发集闸门：F1 {before_f1:.3f} -> {after_f1:.3f}"
                  f"（门槛 +{gate_margin:.2f}）｜误报率 {before_fpr:.3f} -> {after_fpr:.3f}"
                  f"（上限 +{gate_fpr_margin:.2f}）｜漏报率 {before_miss:.3f} -> {after_miss:.3f}"
                  f"（上限 +{gate_miss_margin:.2f}）"
                  + (f"｜绝对目标 <{gate_abs_target:.2f}" if gate_abs_target > 0 else "")
                  + f"｜失败样本 {len(failed_samples)} 条"
                  + f" => {'通过' if accepted else '拒绝'}")
            record_gate_decision(PROJECT_ROOT, draft, before, after, accepted,
                                 reviewer=reviewer or "auto_dev_loop", margin=gate_margin,
                                 fpr_margin=gate_fpr_margin, miss_margin=gate_miss_margin,
                                 abs_target=gate_abs_target,
                                 failed_samples=failed_samples)

        if accepted:
            promote_strategy(
                PROJECT_ROOT, version,
                approved_by=reviewer or "auto_dev_loop",
                note="开发集闸门通过后晋升（不是自动确认，确认人见 approved_by）",
            )
            print(f"  已晋升策略 {version}")
        else:
            print(f"  候选策略 {version} 被拒绝，当前策略保持不变（版本文件保留可追溯）")


def _iter_report_predictions(samples: List[Dict[str, str]], reports_dir: Path):
    """逐个样本读出「真值 + 报告里的风险类型集合」。

    `_collect_cases_from_predictions` 与闸门的失败样本记录共用这一段：
    报告文件的命名规则、findings 状态过滤口径只写一次，避免两处慢慢跑偏。
    """
    for row in samples:
        sample_id = row["sample_id"]
        truth = row.get("risk_type") or "normal"
        report_path = reports_dir / f"{normalize_sample_id(sample_id)}_report.json"
        if not report_path.exists():
            continue
        report = json.loads(report_path.read_text(encoding="utf-8"))
        predicted: Set[str] = {
            f["risk_type"] for f in report.get("findings", [])
            if f.get("status") in POSITIVE_STATUSES
        }
        yield sample_id, truth, report, predicted


def _collect_cases_from_predictions(samples: List[Dict[str, str]], reports_dir: Path) -> List[Dict]:
    """把开发集上的误判转成「人工纠错」案例。

    三类都能成案例，各自的 `kind` 不同：
    - 误报（`false_positive`）：真值 normal，系统报了风险；
    - 误判类型（`misclass`）：真值是 A，系统报了 B；
    - 漏报（`miss`）：真值是 A，系统什么都没报。

    早前漏报一律跳过（"无法指认具体错判"），结果是**自进化只会修误报、永远学不会
    「该报没报」**：实测误报从 11.6% 压到 9.3%，漏报一直卡在 4.7% 没动过。
    漏报虽然指认不出"报错的那一条"，但"该报的 type + 当时的画面"本身就是有效信息，
    所以现在照常入库，只是 `original_risk_type` 记为 normal、`kind` 标成 miss。
    """
    cases: List[Dict] = []
    for sample_id, truth, report, predicted in _iter_report_predictions(samples, reports_dir):
        if truth == "normal":
            for wrong in predicted:
                cases.append(_case(sample_id, report, wrong, "normal",
                                   "开发集标注为正常场景，系统却报了风险，属于误报。",
                                   kind="false_positive"))
        elif truth not in predicted:
            wrong_ones = sorted(predicted - {truth})
            if wrong_ones:
                cases.append(_case(
                    sample_id, report, wrong_ones[0], truth,
                    "开发集标注的真实风险与系统输出不一致，需要修正。",
                    kind="misclass",
                ))
            else:
                cases.append(_case(
                    sample_id, report, "normal", truth,
                    f"开发集标注为「{truth}」，系统没有报出任何风险，属于漏报，"
                    f"需要补上这类证据的判据。",
                    kind="miss",
                ))
    return cases


def _collect_failed_samples(samples: List[Dict[str, str]],
                            reports_dir: Path) -> List[Dict[str, str]]:
    """收集开发集上「预测与真值不一致」的样本，供闸门决策留档。

    结构固定为 {sample_id, truth, predicted}：`truth` 是标注里的 risk_type，
    `predicted` 是报告 findings 的风险类型排序后逗号连接（无 findings 记空串，
    报告缺失记 `<missing_report>`）。

    注意：真值 normal 且系统没报任何风险是**判对**，不算失败样本——直接拿
    空串和 "normal" 比字符串会把开发集里 23 条正常样本全记成失败。

    另注：当前开发集/测试集都假设**单标签样本**（一个 sample_id 只对应一行标注）。
    若将来出现多标签（同 id 多行），此处需按 sample_id 聚合真值后再比对，否则
    「预测恰好等于多标签全集」会被误记成失败。
    """
    failed: List[Dict[str, str]] = []
    seen: Set[str] = set()
    for sample_id, truth, _report, predicted in _iter_report_predictions(samples, reports_dir):
        seen.add(sample_id)
        truth_set = {truth} if truth != "normal" else set()
        if predicted == truth_set:
            continue
        failed.append({
            "sample_id": sample_id,
            "truth": truth,
            "predicted": ",".join(sorted(predicted)),
        })
    # 报告缺失的风险样本：闸门指标里它按「空预测」算漏报（会拒掉候选），
    # 但上面的循环对缺报告样本直接跳过，若不补，拒绝时留档清单会对不上账。
    for row in samples:
        sample_id = row["sample_id"]
        truth = row.get("risk_type") or "normal"
        if sample_id in seen or truth == "normal":
            continue
        failed.append({"sample_id": sample_id, "truth": truth, "predicted": "<missing_report>"})
    return failed


def _case(sample_id: str, report: Dict, original: str, corrected: str, note: str,
          kind: str = "false_positive") -> Dict:
    return {
        "report_sample_id": sample_id,
        "input_path": report.get("input_path"),
        "strategy_version": report.get("strategy_version"),
        "original_risk_type": original,
        "correct_risk_type": corrected,
        "kind": kind,
        "note": note,
        "reviewer": "auto_dev_loop",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="三组对比实验（基础 / 多 Agent / 两轮自进化）")
    parser.add_argument("--labels", default="data/web_labels_test.csv", help="测试集标注 CSV")
    parser.add_argument("--dev-labels", default="data/web_labels_dev.csv", help="开发集标注 CSV（自进化用）")
    parser.add_argument("--groups", default="base,multi", help="要跑的组：base,multi,evolved")
    parser.add_argument("--auto-evolve", action="store_true", help="自动完成两轮自进化后再评 evolved 组")
    parser.add_argument("--rounds", type=int, default=2, help="自进化轮数")
    parser.add_argument("--no-gate", action="store_true",
                        help="关闭开发集闸门（不推荐：关掉就等于候选版本一律晋升，v0.4 的退步就是这么来的）")
    parser.add_argument("--gate-fpr-margin", type=float, default=0.02,
                        help="闸门允许的误报率上升上限（默认 0.02；想更严可设 0.0）")
    parser.add_argument("--gate-margin", type=float, default=0.02,
                        help="开发集闸门要求的最小提升（macro F1 绝对值）。防噪声，默认 0.02："
                             "同配置两次运行 F1 实测能差 0.03~0.11，设 0 会把噪声当提升")
    parser.add_argument("--gate-miss-margin", type=float, default=0.02,
                        help="闸门允许的漏报率上升上限（默认 0.02；只看 F1 会拿漏报换误报）")
    parser.add_argument("--gate-abs-target", type=float, default=0.0,
                        help="绝对目标（如 0.10）：给了就要求候选版本误报率与漏报率都低于它，"
                             "把「课题达标」写进闸门而不是只写在文档里；0 表示不启用")
    parser.add_argument("--reviewer", default="",
                        help="确认人（写入 change_log 的 approved_by；留空记为 auto_dev_loop）")
    parser.add_argument("--out", default="reports/experiments", help="输出根目录")
    parser.add_argument("--mock", action="store_true", help="强制模拟模式")
    parser.add_argument("--workers", type=int, default=1,
                        help="并发样本数（真实模型建议 3~4；免费模型可能 429，失败会记在报告里）")
    parser.add_argument("--sleep", type=float, default=1.0,
                        help="每个样本之间的间隔秒数（默认 1.0；免费模型并发低，调大可减少 429）")
    parser.add_argument("--resume", action="store_true",
                        help="断点续跑：不清空输出目录，跳过已有报告的样本")
    parser.add_argument("--no-git", action="store_true",
                        help="跳过 Git 溯源（非 Git 目录会自动降级；Git 命令均有超时）")
    parser.add_argument("--ensemble", type=int, default=1,
                        help="同一组重复跑几次再投票（默认 1）。3 次一致投票可把误报压到约 7%%")
    parser.add_argument("--ensemble-k", type=int, default=0,
                        help="投票门槛：某风险类型至少几次出现才保留（默认等于 --ensemble）")
    parser.add_argument("--limit", type=int, default=0,
                        help="只跑前 N 个样本（0 表示全部），用于先小样本试跑验证链路")
    args = parser.parse_args()

    backend = describe_backend()
    use_mock = args.mock or backend["mode"] == "mock"
    mode_label = "模拟模式" if use_mock else f"真实模型 {backend['model']}"
    print(f"运行模式：{mode_label}")
    if not use_mock:
        print(f"接口：{backend['base_url']}｜图片传参：{backend.get('image_format')}")
    if mode_label == "模拟模式":
        print("提示：模拟模式下所有结论都会标记为 simulated，指标只能证明评测管线可用，不能作为实验结论。")

    labels_path = PROJECT_ROOT / args.labels
    test_samples = read_samples(labels_path)
    if not test_samples:
        print(f"错误：{args.labels} 中没有样本，请先执行 python scripts/make_demo_dataset.py")
        sys.exit(1)
    if args.limit > 0:
        test_samples = test_samples[: args.limit]
        print(f"已按 --limit 只取前 {len(test_samples)} 个样本")

    out_root = PROJECT_ROOT / args.out
    out_root.mkdir(parents=True, exist_ok=True)
    groups = [g.strip() for g in args.groups.split(",") if g.strip()]

    names = {"base": "基础识别系统（单模型直出）", "multi": "多 Agent + 工具调用", "evolved": "两轮自进化后"}
    run_dirs: List[tuple] = []
    kw = {"sleep": args.sleep, "resume": args.resume, "workers": args.workers}
    group_kw = {**kw, "labels_path": labels_path, "no_git": args.no_git}

    if "base" in groups:
        run_group(names["base"], test_samples, out_root / "base", args.mock, "baseline", **group_kw)
        run_dirs.append((names["base"], out_root / "base"))

    ensemble_k = args.ensemble_k or args.ensemble

    if "multi" in groups:
        run_group_ensemble(names["multi"], test_samples, out_root / "multi", args.mock,
                           "multi_agent", args.ensemble, ensemble_k, **group_kw)
        run_dirs.append((names["multi"], out_root / "multi"))

    if "evolved" in groups or args.auto_evolve:
        dev_samples = read_samples(PROJECT_ROOT / args.dev_labels)
        if not dev_samples:
            print(f"警告：{args.dev_labels} 为空，跳过自进化。")
        else:
            if args.limit > 0:
                dev_samples = dev_samples[: args.limit]
            print("\n=== 开始两轮自进化（仅使用开发集）===")
            auto_evolve(
                dev_samples, args.rounds, args.mock, out_root / "_dev",
                dev_labels_path=PROJECT_ROOT / args.dev_labels,
                gate=not args.no_gate, gate_margin=args.gate_margin,
                gate_fpr_margin=args.gate_fpr_margin,
                gate_miss_margin=args.gate_miss_margin,
                gate_abs_target=args.gate_abs_target,
                reviewer=args.reviewer or "auto_dev_loop", no_git=args.no_git, **kw,
            )
            run_group_ensemble(names["evolved"], test_samples, out_root / "evolved", args.mock,
                               "multi_agent", args.ensemble, ensemble_k, **group_kw)
            run_dirs.append((names["evolved"], out_root / "evolved"))

    # ---------------- 评测 ----------------
    labels = load_labels(labels_path)
    runs = []
    for name, directory in run_dirs:
        preds = load_predictions(directory)
        runs.append((name, directory, evaluate_run(labels, preds, load_costs(directory))))

    header = ""
    if mode_label == "模拟模式":
        header = (
            "> ⚠️ **本表由模拟模式生成**：样本结论均标记为 simulated，只能验证评测管线是否跑通，\n"
            "> **不能作为实验结果**。接入真实模型 API 后重新运行本脚本才会得到有效数据。\n\n"
        )
    elif args.limit > 0:
        header = (
            f"> ⚠️ **本表仅用前 {len(test_samples)} 个样本**（`--limit` 试跑），"
            "指标只用于确认链路可用，**不是最终实验结果**。\n\n"
        )

    md_path = out_root / "comparison.md"
    md_path.write_text(header + render_markdown(runs), encoding="utf-8")
    json_path = out_root / "comparison.json"
    json_path.write_text(
        json.dumps({name: m for name, _, m in runs}, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("\n=== 对比结果 ===")
    for name, _, m in runs:
        print(f"{name}：macro F1={m['macro']['f1']:.3f}｜micro F1={m['micro']['f1']:.3f}"
              f"｜误报样本率={m['false_positive_rate']:.3f}｜漏报样本率={m['miss_rate']:.3f}")
    print(f"\n对比表：{md_path}")
    print(f"指标 JSON：{json_path}")
    print(f"当前策略版本：{', '.join(list_versions(PROJECT_ROOT))}")


if __name__ == "__main__":
    main()
