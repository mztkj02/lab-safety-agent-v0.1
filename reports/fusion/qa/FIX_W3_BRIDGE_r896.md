# FIX_W3_BRIDGE_r896 — 修复 W3-BR-01（data.yaml `path: .`）

- 范围：**仅 W3-BR-01**（P1）。W3-BR-02 起的 P2 全部未动。
- 修改文件：`src/continuous_learning.py`（-1 行）；新增回归 `tests/test_fix_w3_bridge_r896.py`。
- 产物：本报告、`reports/fusion/qa/fix_w3_bridge_r896_pytest.txt`。
- 未 commit、未重启服务、未删数据、未联网、未调模型、未打印 key。

## 1. 根因与修法

`export_yolo_dataset` 生成 `data.yaml` 时写了 `path: .`。Ultralytics 8.x 的 `check_det_dataset` 先取 `data["path"]`；`Path(".").exists()` 恒为真，于是把数据集根解析成**进程当前工作目录**，而不是 yaml 所在目录。按 `scripts/export_yolo_corrections.py` 默认设置从项目根运行时，会去找 `<项目根>/images/train` 并报 `FileNotFoundError`。

最小修复：删掉 `path: .` 这一行。`check_det_dataset` 在 `path` 缺失时回退到 `Path(data["yaml_file"]).parent`（`ultralytics/data/utils.py:793`；`YAML.load(..., append_filename=True)` 会在 `:684` 写入 `yaml_file`）。`train: images/train` / `val: images/train` 相对于 yaml 自身目录解析，因此输出目录不管从哪个 cwd 调用都能定位。

```diff
--- a/src/continuous_learning.py
+++ b/src/continuous_learning.py
@@
     names = "\n".join(f"  {idx}: {json.dumps(name, ensure_ascii=False)}" for idx, name in enumerate(classes))
     data_yaml = output_dir / "data.yaml"
     data_yaml.write_text(
-        "path: .\n"
         "train: images/train\n"
         "val: images/train\n"
         f"names:\n{names}\n",
         encoding="utf-8",
     )
```

修复后位置：`src/continuous_learning.py:297-303`。

## 2. 先失败、后通过的回归

新增 `tests/test_fix_w3_bridge_r896.py::test_export_data_yaml_train_resolves_from_other_cwd`：

1. 用 `CorrectionRecord(status="approved", reviewer="reviewer")` 导出 YOLO 数据；
2. `monkeypatch.chdir(tmp_path / "some_other_cwd")`，模拟用户从任意非输出目录运行训练/校验；
3. 调用真实 `ultralytics.data.utils.check_det_dataset(str(data_yaml))`，断言 `info["train"]` 与 `info["val"]` 都等于 `<out>/images/train` 的 resolve 路径。

修复前运行（原始输出见临时记录 `D:\XHHinfo\tmp\fix_w3_bridge_before.txt`）：

```text
FAILED tests/test_fix_w3_bridge_r896.py::test_export_data_yaml_train_resolves_from_other_cwd
E   FileNotFoundError: Dataset '...\yolo_corrections\data.yaml' images not found,
    missing path '...\some_other_cwd\images\train'
1 failed in 3.46s
```

修复后：

```text
$ .venv\Scripts\python.exe -m pytest tests\test_fix_w3_bridge_r896.py tests\test_continuous_learning.py tests\test_continuous_learning_integration.py -q
.................                                                        [100%]
17 passed in 8.71s
```

原始输出：`reports/fusion/qa/fix_w3_bridge_r896_pytest.txt`（exit 0）。

## 3. 影响评估与边界

- 只删掉一个 yaml 键；`train`/`val` 相对路径不变，`names`、`classes.txt`、标签/图像格式、返回结构均不变，现有 `tests/test_continuous_learning.py` 的导出断言继续通过。
- 不再依赖 cwd；输出目录仍可整体搬移（相对路径基于 yaml 位置）。
- 未修复 W3-BR-01 之外的任何条目（W3-BR-02..16 不动）。
- 测试使用环境已有的 `ultralytics`（`importorskip`）；若运行环境没有该包，回归会 skip，不把缺依赖误报成通过。
