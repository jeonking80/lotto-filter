"""동행복권 역대 당첨 데이터 수집·캐시 — 기획서 '데이터 연동' 구현.

2026-11 사이트 개편으로 구 common.do JSON은 폐기됐다. 개편 사이트의 추첨결과
페이지(lt645/result)가 쓰는 JSON 엔드포인트 lt645/selectPstLt645InfoNew.do 를 쓴다.

draws.json 형식: [{"no": 1, "date": "2002-12-07", "numbers": [...6개 오름차순], "bonus": n}, ...]
"""
from __future__ import annotations

import json
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path

from .filters import FilterConfig, HistoryContext

BASE = "https://www.dhlottery.co.kr"
RESULT_PAGE = BASE + "/lt645/result"
ENDPOINT = BASE + "/lt645/selectPstLt645InfoNew.do?srchDir={direction}&srchLtEpsd={no}"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_FILE = DATA_DIR / "draws.json"
DEBUG_FILE = DATA_DIR / "raw_debug.txt"

_opener = None


def _get_opener():
    """추첨결과 페이지를 한 번 방문해 세션 쿠키를 받은 opener."""
    global _opener
    if _opener is None:
        jar = CookieJar()
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        op.addheaders = [
            ("User-Agent", UA),
            ("Referer", RESULT_PAGE),
            ("Accept", "application/json, text/javascript, */*; q=0.01"),
        ]
        op.open(RESULT_PAGE, timeout=20).read()
        _opener = op
    return _opener


def fetch_window(no: int, direction: str = "center") -> dict:
    """회차 no 주변 데이터를 JSON으로 받는다. HTML이 오면 디버그 파일로 남기고 실패."""
    raw = _get_opener().open(ENDPOINT.format(direction=direction, no=no), timeout=20).read()
    text = raw.decode("utf-8", errors="replace")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        DEBUG_FILE.write_text(text[:20000], encoding="utf-8")
        raise RuntimeError(
            f"JSON이 아닌 응답을 받았습니다 (앞부분을 {DEBUG_FILE}에 저장). "
            "사이트가 다시 바뀌었거나 접근이 차단된 것일 수 있습니다."
        )


def _extract_draws(obj) -> list[dict]:
    """selectPstLt645InfoNew.do 응답(data.list[])에서 회차 정보를 뽑는다."""
    found: list[dict] = []
    items = (obj.get("data") or {}).get("list") or []
    for it in items:
        try:
            numbers = sorted(it[f"tm{i}WnNo"] for i in range(1, 7))
            ymd = str(it["ltRflYmd"])
            found.append({
                "no": it["ltEpsd"],
                "date": f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:8]}" if len(ymd) == 8 else ymd,
                "numbers": numbers,
                "bonus": it.get("bnsWnNo"),
            })
        except (KeyError, TypeError):
            continue
    uniq = {d["no"]: d for d in found}
    return [uniq[k] for k in sorted(uniq)]


def dump_shape(no: int = 1200) -> str:
    """응답 구조 확인용: 최상위 키와 추출 결과를 요약."""
    obj = fetch_window(no)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DEBUG_FILE.write_text(json.dumps(obj, ensure_ascii=False, indent=2)[:40000], encoding="utf-8")
    draws = _extract_draws(obj)
    return (
        f"최상위 키: {list(obj) if isinstance(obj, dict) else type(obj).__name__}\n"
        f"추출된 회차: {[d['no'] for d in draws]}\n"
        f"전체 응답은 {DEBUG_FILE} 저장"
    )


def load_draws(path: Path = DATA_FILE) -> list[dict]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return []


def save_draws(draws: list[dict], path: Path = DATA_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(draws, ensure_ascii=False), encoding="utf-8")


def update(path: Path = DATA_FILE, progress=None) -> list[dict]:
    """저장된 마지막 회차 다음부터 최신 회차까지 증분 수집.

    center 윈도가 여러 회차를 돌려주면 그만큼 건너뛰며 요청 수를 줄인다.
    """
    draws = load_draws(path)
    known = {d["no"] for d in draws}
    cursor = (max(known) if known else 0) + 1
    stall = 0
    while stall < 2:  # 새 회차가 더 안 나오면 최신 도달로 판단
        window = _extract_draws(fetch_window(cursor))
        new = [d for d in window if d["no"] not in known]
        if new:
            draws.extend(new)
            known.update(d["no"] for d in new)
            stall = 0
        else:
            stall += 1
        top = max((d["no"] for d in window), default=cursor)
        if top < cursor:  # 미래 회차 요청: 더 없음
            break
        cursor = max(cursor + 1, top + 1)
        if progress and len(known) % 100 < len(new):
            progress(len(known), 0)
    draws.sort(key=lambda d: d["no"])
    save_draws(draws, path)
    return draws


def build_context(draws: list[dict], cfg: FilterConfig, upto: int | None = None) -> HistoryContext:
    """동적 필터용 캐시 생성. upto를 주면 그 회차 '이전'까지만 사용 (백테스팅용)."""
    if upto is not None:
        draws = [d for d in draws if d["no"] < upto]
    if not draws:
        return HistoryContext()
    history = frozenset(tuple(d["numbers"]) for d in draws)
    last = frozenset(draws[-1]["numbers"])
    recent = draws[-cfg.cold_window:]
    appeared = set()
    for d in recent:
        appeared.update(d["numbers"])
    cold = frozenset(range(1, 46)) - appeared
    return HistoryContext(history_set=history, last_draw=last, cold_numbers=frozenset(cold))
