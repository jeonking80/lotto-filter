"""8개 제외 규칙 — 기획서 '필터 규칙 상세' 구현.

모든 규칙은 순수 함수다: 입력은 오름차순 정렬된 6개 번호 튜플(+필요 시 이력 컨텍스트),
출력은 탈락 사유 문자열 또는 None(통과).
"""
from __future__ import annotations

from dataclasses import dataclass, field

PRIMES = frozenset({2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43})
MULTIPLES_OF_3 = frozenset(range(3, 46, 3))

Combo = tuple[int, int, int, int, int, int]


@dataclass(frozen=True)
class FilterConfig:
    """사용자 설정. 기본값은 기획서의 기본 모드."""
    ac_min: int = 5            # AC값 하한 (4 / 5 / 7)
    exclude_3con: bool = False  # 3연번 제외 옵션 (기본 OFF)
    exclude_prev3: bool = False  # 직전 회차 3개 중복 제외 옵션 (기본 OFF)
    cold_window: int = 10      # 규칙 8의 미출현 기준 회차 수


@dataclass(frozen=True)
class HistoryContext:
    """동적 필터(1·6·8)가 참조하는 인메모리 캐시."""
    history_set: frozenset = frozenset()   # 역대 1등 번호: 정렬 튜플의 집합
    last_draw: frozenset = frozenset()     # 직전 회차 본번호 6개
    cold_numbers: frozenset = frozenset()  # 최근 N회차 미출현 번호


def ac_value(combo: Combo) -> int:
    """AC값 = 15쌍 차잇값의 고유 개수 - 5. 범위 0~10."""
    diffs = {combo[j] - combo[i] for i in range(6) for j in range(i + 1, 6)}
    return len(diffs) - 5


def max_consecutive_run(combo: Combo) -> int:
    """정렬된 조합에서 가장 긴 연속 번호 길이."""
    best = run = 1
    for prev, cur in zip(combo, combo[1:]):
        run = run + 1 if cur == prev + 1 else 1
        best = max(best, run)
    return best


def band_counts(combo: Combo) -> list[int]:
    """구간(1~10, 11~20, 21~30, 31~40, 41~45)별 개수."""
    counts = [0] * 5
    for n in combo:
        counts[min((n - 1) // 10, 4)] += 1
    return counts


def max_same_last_digit(combo: Combo) -> int:
    counts = [0] * 10
    for n in combo:
        counts[n % 10] += 1
    return max(counts)


# --- 규칙 함수: 통과하면 None, 걸리면 사유 문자열 ---

def rule2_consecutive(combo: Combo, cfg: FilterConfig) -> str | None:
    limit = 3 if cfg.exclude_3con else 4
    run = max_consecutive_run(combo)
    if run >= limit:
        return f"규칙2: {run}연번 포함"
    return None


def rule3_ac(combo: Combo, cfg: FilterConfig) -> str | None:
    ac = ac_value(combo)
    if ac < cfg.ac_min:
        return f"규칙3: AC값 {ac} < 하한 {cfg.ac_min}"
    return None


def rule4_band(combo: Combo) -> str | None:
    peak = max(band_counts(combo))
    if peak >= 5:
        return f"규칙4: 한 구간에 {peak}개 몰림"
    return None


def rule5_last_digit(combo: Combo) -> str | None:
    peak = max_same_last_digit(combo)
    if peak >= 4:
        return f"규칙5: 같은 끝수 {peak}개"
    return None


def rule7_special_set(combo: Combo) -> str | None:
    s = set(combo)
    if s <= PRIMES:
        return "규칙7: 6개 모두 소수"
    if s <= MULTIPLES_OF_3:
        return "규칙7: 6개 모두 3의 배수"
    return None


def rule1_history(combo: Combo, ctx: HistoryContext) -> str | None:
    if combo in ctx.history_set:
        return "규칙1: 역대 1등 번호와 완전 일치"
    return None


def rule6_prev_overlap(combo: Combo, ctx: HistoryContext, cfg: FilterConfig) -> str | None:
    limit = 3 if cfg.exclude_prev3 else 4
    overlap = len(ctx.last_draw & set(combo))
    if ctx.last_draw and overlap >= limit:
        return f"규칙6: 직전 회차와 {overlap}개 일치"
    return None


def rule8_cold(combo: Combo, ctx: HistoryContext) -> str | None:
    if ctx.cold_numbers and set(combo) <= ctx.cold_numbers:
        return f"규칙8: 최근 미출현 번호만으로 구성"
    return None


def check(combo: Combo, ctx: HistoryContext, cfg: FilterConfig) -> str | None:
    """정적 필터(연산 저렴) 먼저, 동적 필터(캐시 조회) 나중.
    첫 탈락 사유를 반환하고, 모두 통과하면 None."""
    return (
        rule2_consecutive(combo, cfg)
        or rule4_band(combo)
        or rule5_last_digit(combo)
        or rule7_special_set(combo)
        or rule3_ac(combo, cfg)
        or rule1_history(combo, ctx)
        or rule6_prev_overlap(combo, ctx, cfg)
        or rule8_cold(combo, ctx)
    )


def check_all(combo: Combo, ctx: HistoryContext, cfg: FilterConfig) -> list[str]:
    """백테스팅용: 모든 규칙을 끝까지 검사해 걸린 사유 전부를 반환."""
    results = [
        rule1_history(combo, ctx),
        rule2_consecutive(combo, cfg),
        rule3_ac(combo, cfg),
        rule4_band(combo),
        rule5_last_digit(combo),
        rule6_prev_overlap(combo, ctx, cfg),
        rule7_special_set(combo),
        rule8_cold(combo, ctx),
    ]
    return [r for r in results if r]
