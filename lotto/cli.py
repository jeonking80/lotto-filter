"""CLI — generate / update / backtest / check 하위 명령."""
from __future__ import annotations

import argparse
import sys

from . import backtest as bt
from .data import build_context, load_draws, update
from .filters import FilterConfig, ac_value, check_all, max_consecutive_run
from .generator import generate
from .store import append, clear_history, generated_set, load_history

DISCLAIMER = "* 모든 조합의 당첨 확률은 동일합니다(1/8,145,060). 필터는 확률을 높이지 않습니다."


def _cfg(args) -> FilterConfig:
    return FilterConfig(
        ac_min=args.ac_min,
        exclude_3con=args.exclude_3con,
        exclude_prev3=args.exclude_prev3,
        cold_window=args.cold_window,
    )


def _add_filter_opts(p: argparse.ArgumentParser) -> None:
    p.add_argument("--ac-min", type=int, default=5, choices=[4, 5, 7], help="AC값 하한 (기본 5)")
    p.add_argument("--exclude-3con", action="store_true", help="3연번 제외 옵션")
    p.add_argument("--exclude-prev3", action="store_true", help="직전 회차 3개 중복 제외 옵션")
    p.add_argument("--cold-window", type=int, default=10, help="규칙 8 미출현 기준 회차 수 (기본 10)")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="lotto", description="규칙 필터 기반 로또 번호 생성기")
    sub = parser.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate", help="번호 생성")
    g.add_argument("-n", "--games", type=int, default=5, choices=range(1, 6), help="게임 수 (1~5)")
    g.add_argument("--include", type=int, nargs="*", default=[], help="고정수")
    g.add_argument("--exclude", type=int, nargs="*", default=[], help="제외수")
    g.add_argument("--details", action="store_true", help="조합별 상세 수치 표시")
    _add_filter_opts(g)

    sub.add_parser("update", help="동행복권 당첨 데이터 수집/갱신")

    pr = sub.add_parser("probe", help="새 엔드포인트 응답 구조 확인(개발용)")
    pr.add_argument("--round", type=int, default=1200)

    w = sub.add_parser("web", help="웹 UI 서버 실행")
    w.add_argument("--port", type=int, default=8645)

    b = sub.add_parser("backtest", help="역대 1등 번호에 필터 역적용")
    _add_filter_opts(b)

    h = sub.add_parser("history", help="지금까지 생성한 번호 이력 보기")
    h.add_argument("-n", "--limit", type=int, default=20, help="표시 개수 (기본 20, 0=전체)")
    h.add_argument("--reset", action="store_true", help="이력 전체 삭제 (넘버링 #1부터 재시작)")

    c = sub.add_parser("check", help="내 번호 6개가 필터를 통과하는지 검사")
    c.add_argument("numbers", type=int, nargs=6, help="번호 6개")
    _add_filter_opts(c)

    args = parser.parse_args(argv)

    if args.command == "web":
        from .web import serve
        serve(args.port)
        return 0

    if args.command == "history":
        if args.reset:
            print(f"{clear_history()}게임 이력을 삭제했습니다. 넘버링은 #1부터 다시 시작합니다.")
            return 0
        history = load_history()
        if not history:
            print("아직 생성한 번호가 없습니다.")
            return 0
        rows = list(reversed(history))
        if args.limit:
            rows = rows[:args.limit]
        for r in rows:
            nums = " ".join(f"{n:2d}" for n in r["numbers"])
            base = f"제{r['base_no']}회 기준" if r.get("base_no") else "이력 데이터 없이 생성"
            opts = ""
            if r.get("include"):
                opts += ", 고정 " + "·".join(map(str, r["include"]))
            if r.get("exclude"):
                opts += ", 제외 " + "·".join(map(str, r["exclude"]))
            print(f"#{r['id']:<4} {r['created']}  {nums}   (AC={r['ac']}, {base}{opts})")
        print(f"총 {len(history)}게임 생성됨")
        return 0

    if args.command == "probe":
        from .data import dump_shape
        print(dump_shape(args.round))
        return 0

    if args.command == "update":
        before = len(load_draws())
        draws = update(progress=lambda i, n: print(f"  {i}회차까지 수집..."))
        print(f"총 {len(draws)}회차 저장 (신규 {len(draws) - before}회차)")
        return 0

    draws = load_draws()
    if not draws:
        print("저장된 당첨 데이터가 없습니다. 먼저 `lotto update`를 실행하세요.", file=sys.stderr)
        if args.command in ("backtest",):
            return 1
        print("규칙 1·6·8 없이 정적 필터만으로 진행합니다.", file=sys.stderr)

    cfg = _cfg(args)
    ctx = build_context(draws, cfg) if draws else build_context([], cfg)

    if args.command == "generate":
        if draws:
            print(f"기준 데이터: 제{draws[-1]['no']}회({draws[-1]['date']})까지 반영")
        history = load_history()
        games = generate(args.games, ctx, cfg,
                         include=frozenset(args.include), exclude=frozenset(args.exclude),
                         banned=generated_set(history))
        records = append(history, games, draws[-1]["no"] if draws else None, cfg,
                         include=frozenset(args.include), exclude=frozenset(args.exclude))
        for game, rec in zip(games, records):
            nums = " ".join(f"{n:2d}" for n in game.numbers)
            line = f"#{rec['id']:<4} {nums}"
            if args.details:
                line += (f"   (AC={ac_value(game.numbers)}, 최장연속={max_consecutive_run(game.numbers)},"
                         f" 재추첨 {game.attempts - 1}회)")
            print(line)
        print(f"이력에 저장됨 (#{records[0]['id']}~#{records[-1]['id']}) — 같은 조합은 다시 나오지 않습니다")
        print(DISCLAIMER)
        return 0


    if args.command == "backtest":
        print(bt.report(bt.run(draws, cfg)))
        return 0

    if args.command == "check":
        combo = tuple(sorted(args.numbers))
        if len(set(combo)) != 6 or combo[0] < 1 or combo[-1] > 45:
            print("1~45 범위의 서로 다른 번호 6개를 입력하세요.", file=sys.stderr)
            return 1
        reasons = check_all(combo, ctx, cfg)
        hits = sum(1 for d in draws if tuple(d["numbers"]) == combo)
        print(f"번호: {' '.join(map(str, combo))}  (AC={ac_value(combo)})")
        print("필터: " + ("모두 통과" if not reasons else "; ".join(reasons)))
        if draws:
            print(f"역대 1등 완전 일치: {hits}회")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
