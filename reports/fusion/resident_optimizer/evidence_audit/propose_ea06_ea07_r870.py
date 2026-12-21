"""r870: generate a reviewable mainline patch for EA-06 + EA-07 (does NOT edit mainline).

Writes proposed_ea06_ea07_r870.diff next to this script. Use ``git apply --check``
to inspect applicability; no repository file is written by this generator.
"""
from __future__ import annotations

import difflib
from pathlib import Path

AREA = Path(__file__).resolve().parent
ROOT = AREA.parents[3]
TARGET = ROOT / "src" / "shadow_evidence_store.py"
OUT = AREA / "proposed_ea06_ea07_r870.diff"


def build():
    original = TARGET.read_text(encoding="utf-8")
    assert "r870 EA-06" not in original and "r870 EA-07" not in original

    # ---- EA-06: fail closed when the audit chain (which grants rollback waivers) is invalid.
    old_tail = (
        "                for item in rb.get(\"errors\") or []:\n"
        "                    v[\"errors\"].append({**item, \"scope\": \"review_bindings\"})\n"
        "        return v\n"
    )
    new_tail = (
        "                for item in rb.get(\"errors\") or []:\n"
        "                    v[\"errors\"].append({**item, \"scope\": \"review_bindings\"})\n"
        "        if verify_bindings:\n"
        "            # r870 EA-06: bindings trust audited rollback waivers; verify that\n"
        "            # audit chain itself before accepting any waiver.\n"
        "            audit_check = self.verify_audit()\n"
        "            v[\"audit\"] = audit_check\n"
        "            if not audit_check.get(\"ok\"):\n"
        "                v[\"ok\"] = False\n"
        "                if v.get(\"first_bad_index\") is None and audit_check.get(\"first_bad\") is not None:\n"
        "                    v[\"first_bad_index\"] = audit_check[\"first_bad\"]\n"
        "                v.setdefault(\"errors\", []).append(\n"
        "                    {\"index\": None, \"error\": \"store_audit_verify_failed\", \"scope\": \"audit\"})\n"
        "        return v\n"
    )
    assert original.count(old_tail) == 1
    updated = original.replace(old_tail, new_tail)

    # ---- EA-07: read sidecars + take all backups before replacing any original file.
    rb_start = updated.index("    def rollback_to(self, record_index: int) -> dict[str, Any]:\n")
    start = updated.index("            self.backup_dir.mkdir(parents=True, exist_ok=True)\n", rb_start)
    end = updated.index("            self._audit(\"ledger_rolled_back\", {", start)
    old_block = updated[start:end]
    assert "q_keep =" in old_block and "os.replace(tmp, self.ledger_path)" in old_block
    new_block = '''            keep = [e for e in entries if e.get("index", -1) <= record_index]
            removed = [e for e in entries if e.get("index", -1) > record_index]
            removed_review_ids = sorted({
                str(e["record"].get("review_id")) for e in removed
                if isinstance(e.get("record"), Mapping)
                and e["record"].get("record_type") == REVIEW_MIRROR_TYPE
                and e["record"].get("action") != "undo" and e["record"].get("review_id")
            })
            removed_feedback_ids = sorted({
                str(e["record"].get("feedback_id")) for e in removed
                if isinstance(e.get("record"), Mapping)
                and e["record"].get("record_type") == FEEDBACK_MIRROR_TYPE
                and e["record"].get("feedback_id")
            })

            # ---- rewind human-review queue + status events to the same point ----
            def _anchor(item: Mapping[str, Any], default: int) -> int:
                for key in ("_ledger_head_index", "ledger_index"):
                    value = item.get(key)
                    if isinstance(value, int) and not isinstance(value, bool):
                        return value
                return default

            # r870 EA-07: read + compute every sidecar BEFORE touching any file.
            try:
                q_before, _ = self._read_lines(self.queue_path, recover_tail=True)
                ev_before, _ = self._read_lines(self.queue_events_path, recover_tail=True)
            except Exception as exc:
                return {"ok": False, "error": f"queue_read_failed:{exc}", "verify": chain}
            q_keep = [q for q in q_before if _anchor(q, old_head) <= record_index]
            ev_keep = [e for e in ev_before if _anchor(e, old_head) <= record_index]

            self.backup_dir.mkdir(parents=True, exist_ok=True)
            stamp = f"{int(time.time() * 1000)}_{uuid.uuid4().hex[:8]}"
            bak = self.backup_dir / f"ledger_before_rollback_{stamp}.jsonl"
            q_bak = self.backup_dir / f"queue_before_rollback_{stamp}.jsonl"
            ev_bak = self.backup_dir / f"queue_events_before_rollback_{stamp}.jsonl"
            # r870 EA-07: back up + stage all three files before replacing the originals.
            shutil.copy2(self.ledger_path, bak)
            shutil.copy2(self.queue_path, q_bak)
            shutil.copy2(self.queue_events_path, ev_bak)
            payloads = (
                (self.ledger_path, b"".join(_canon(e).encode("utf-8") + b"\\n" for e in keep)),
                (self.queue_path, b"".join(_canon(r).encode("utf-8") + b"\\n" for r in q_keep)),
                (self.queue_events_path, b"".join(_canon(r).encode("utf-8") + b"\\n" for r in ev_keep)),
            )
            staged = []
            for path, data in payloads:
                tmp = path.with_suffix(path.suffix + ".tmp")
                tmp.write_bytes(data)
                staged.append((tmp, path))
            for tmp, path in staged:
                os.replace(tmp, path)
'''
    updated = updated[:start] + new_block + updated[end:]
    assert updated != original
    return original, updated


def main():
    old, new = build()
    rel = "src/shadow_evidence_store.py"
    diff = list(difflib.unified_diff(
        old.splitlines(), new.splitlines(),
        fromfile=f"a/{rel}", tofile=f"b/{rel}", lineterm="", n=3,
    ))
    header = [
        "diff --git a/src/shadow_evidence_store.py b/src/shadow_evidence_store.py",
        "--- a/src/shadow_evidence_store.py",
        "+++ b/src/shadow_evidence_store.py",
    ]
    body = [line for line in diff if not line.startswith("--- ") and not line.startswith("+++ ")]
    # Write LF bytes explicitly: Windows text mode would turn LF into CRLF and
    # git apply would then treat the CR as content in the context lines.
    OUT.write_bytes(("\n".join(header + body) + "\n").encode("utf-8"))
    print({"patch": str(OUT), "bytes": OUT.stat().st_size, "lines": len(header + body)})


if __name__ == "__main__":
    main()
