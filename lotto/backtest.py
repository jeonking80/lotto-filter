"""백테스팅: 역대 1등 번호 전체에 8개 필터를 역적용해 실제 걸림 횟수를 센다.

각 회차의 당첨 조합을, 그 회차 '이전'까지의 이력만 아는 상태로 검사한다.
"""
from __future__ import annotations

from collections import Counter

from .data import build_context
from .filters import FilterConfig, check_all


def run(draws: list[dict], cfg: FilterConfig) -> dict:
    rule_hits: Counter = Counter()
    blocked: list[tuple[int, list[str]]] = []
    for d in draws:
        ctx = build_context(draws, cfg, upto=d["no"])
        reasons = check_all(tuple(d["numbers"]), ctx, cfg)
        if reasons:
            blocked.append((d["no"], reasons))
            for r in reasons:
                rule_hits[r.split(":")[0]] += 1
    total = len(draws)
    return {
        "total": total,
        "blocked": blocked,
        "rule_hits": dict(sorted(rule_hits.items())),
        "pass_rate": (total - len(blocked)) / total if total else 0.0,
    }


def report(result: dict) -> str:
    lines = [
        f"검사한 역대 당첨 조합: {result['total']}회",
        f"필터에 걸린 당첨 조합: {len(result['blocked'])}회 (통과율 {result['pass_rate'] * 100:.2f}%)",
    ]
    if result["rule_hits"]:
        lines.append("규칙별 걸림 횟수:")
        for rule, n in result["rule_hits"].items():
            lines.append(f"  {rule}: {n}회")
    if result["blocked"]:
        lines.append("걸린 회차 상세:")
        for no, reasons in result["blocked"]:
            lines.append(f"  제{no}회: {'; '.join(reasons)}")
    return "\n".join(lines)
