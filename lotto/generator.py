"""기각 샘플링 번호 생성기 — 기획서 '생성 방식' 구현."""
from __future__ import annotations

import secrets
from dataclasses import dataclass

from .filters import Combo, FilterConfig, HistoryContext, check

_rng = secrets.SystemRandom()

MAX_RETRIES = 10_000  # 안전장치: 옵션·고정수 조합이 불가능할 때 무한 루프 방지


@dataclass(frozen=True)
class Game:
    numbers: Combo
    attempts: int  # 이 조합을 얻기까지의 추첨 횟수(기각 포함)


def draw_once(include: frozenset = frozenset(), exclude: frozenset = frozenset()) -> Combo:
    pool = [n for n in range(1, 46) if n not in include and n not in exclude]
    picked = set(include) | set(_rng.sample(pool, 6 - len(include)))
    return tuple(sorted(picked))


def generate(
    n_games: int,
    ctx: HistoryContext,
    cfg: FilterConfig,
    include: frozenset = frozenset(),
    exclude: frozenset = frozenset(),
    banned: frozenset = frozenset(),
) -> list[Game]:
    """banned: 과거에 이미 생성해 준 조합들 — 다시 내놓지 않는다."""
    if include & exclude:
        raise ValueError("고정수와 제외수가 겹칩니다")
    if len(include) > 6 or len(exclude) > 39:
        raise ValueError("고정수는 6개 이하, 제외수는 39개 이하여야 합니다")
    games: list[Game] = []
    seen: set[Combo] = set(banned)
    attempts = 0
    while len(games) < n_games:
        if attempts >= MAX_RETRIES:
            raise RuntimeError(
                f"{MAX_RETRIES}회 안에 조건을 만족하는 조합을 찾지 못했습니다. "
                "고정수·제외수나 옵션 조합이 너무 제한적인지 확인하세요."
            )
        attempts += 1
        combo = draw_once(include, exclude)
        if combo in seen:
            continue
        if check(combo, ctx, cfg) is None:
            games.append(Game(numbers=combo, attempts=attempts))
            seen.add(combo)
            attempts = 0
    return games
