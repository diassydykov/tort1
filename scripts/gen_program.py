#!/usr/bin/env python3
"""Build static/subject_program.js from curriculum + label tables."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = json.loads((Path(__file__).parent / "curriculum_labels.json").read_text(encoding="utf-8"))
SUBJECT_PROGRAM = LABELS["subject_program"]
GENERIC_PROGRAM = LABELS["generic_program"]
TR = LABELS["translations"]


def collect_keys():
    secs, tops = set(), set()
    for sections in SUBJECT_PROGRAM.values():
        for sec, tlist in sections.items():
            secs.add(sec)
            tops.update(tlist)
    for sec, tlist in GENERIC_PROGRAM.items():
        secs.add(sec)
        tops.update(tlist)
    return secs, tops


def tri(ru: str) -> list[str]:
    if ru in TR:
        v = TR[ru]
        return [v["ru"], v["kz"], v["en"]]
    return [ru, ru, ru]


def main():
    secs, tops = collect_keys()
    prog_secs = {k: tri(k) for k in sorted(secs)}
    prog_tops = {k: tri(k) for k in sorted(tops)}
    missing = [k for k in sorted(secs | tops) if k not in TR]
    if missing:
        raise SystemExit(f"Missing {len(missing)} translations: {missing[:5]}...")
    out = ROOT / "static/subject_program.js"
    lines = [
        "// Subject programs — Atamura-style sections (minimal, expandable)",
        f"const SUBJECT_PROGRAM={json.dumps(SUBJECT_PROGRAM, ensure_ascii=False, separators=(',', ':'))};",
        f"const GENERIC_PROGRAM={json.dumps(GENERIC_PROGRAM, ensure_ascii=False, separators=(',', ':'))};",
        f"const PROG_SECS_L={json.dumps(prog_secs, ensure_ascii=False, separators=(',', ':'))};",
        f"const PROG_TOPS_L={json.dumps(prog_tops, ensure_ascii=False, separators=(',', ':'))};",
        "",
    ]
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"OK: {len(secs)} sections, {len(tops)} topics -> {out}")


if __name__ == "__main__":
    main()
