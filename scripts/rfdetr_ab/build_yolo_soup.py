from __future__ import annotations

import argparse
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", nargs="+", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    states = [torch.load(path, map_location="cpu", weights_only=False) for path in args.inputs]
    models = [state.get("model", state) for state in states]
    sd = models[0].state_dict()
    averaged = {}
    for key, value in sd.items():
        if not torch.is_floating_point(value):
            averaged[key] = value
            continue
        total = value.clone()
        count = 1
        for model in models[1:]:
            other = model.state_dict()[key]
            if other.shape == value.shape:
                total += other
                count += 1
        averaged[key] = total / count
    models[0].load_state_dict(averaged)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model": models[0], "train_args": getattr(models[0], "args", None), "source_inputs": [str(path) for path in args.inputs]}, args.out)
    print(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
