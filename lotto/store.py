"""생성 이력 저장소 — 한 번 나온 조합은 기록해 두고 다시 내놓지 않는다.

generated.json 형식:
[{"id": 1, "created": "2026-12-02 21:40:11", "numbers": [...6개],
  "ac": 9, "base_no": 1252, "ac_min": 5, "exclude_3con": false, "exclude_prev3": false}, ...]
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .data import DATA_DIR
from .filters import FilterConfig, ac_value

GEN_FILE = DATA_DIR / "generated.json"


def load_history(path: Path = GEN_FILE) -> list[dict]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return []


def generated_set(history: list[dict]) -> frozenset:
    return frozenset(tuple(r["numbers"]) for r in history)


def clear_history(path: Path = GEN_FILE) -> int:
    """이력을 모두 지운다(넘버링도 #1부터 다시 시작). 지운 레코드 수를 반환."""
    count = len(load_history(path))
    if path.exists():
        path.write_text("[]", encoding="utf-8")
    return count


def append(history: list[dict], games, base_no: int | None, cfg: FilterConfig,
           path: Path = GEN_FILE,
           include: frozenset = frozenset(), exclude: frozenset = frozenset()) -> list[dict]:
    """생성된 게임들을 이력에 추가하고 저장. 추가된 레코드를 반환."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    next_id = max((r["id"] for r in history), default=0) + 1
    records = []
    for g in games:
        records.append({
            "id": next_id,
            "created": now,
            "numbers": list(g.numbers),
            "ac": ac_value(tuple(g.numbers)),
            "base_no": base_no,
            "ac_min": cfg.ac_min,
            "exclude_3con": cfg.exclude_3con,
            "exclude_prev3": cfg.exclude_prev3,
        })
        if include:
            records[-1]["include"] = sorted(include)
        if exclude:
            records[-1]["exclude"] = sorted(exclude)
        next_id += 1
    history.extend(records)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(history, ensure_ascii=False, indent=1), encoding="utf-8")
    return records
