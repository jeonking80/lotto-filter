"""웹 UI — 표준 라이브러리만 쓰는 로컬 서버 (기획서 '화면과 기능' 구현)."""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .data import build_context, load_draws
from .filters import FilterConfig, ac_value, check_all, max_consecutive_run
from .generator import generate
from .store import append, generated_set, load_history

STATIC = Path(__file__).resolve().parent / "static"


def _cfg_from_query(q: dict) -> FilterConfig:
    ac_min = int(q.get("ac_min", ["5"])[0])
    if ac_min not in (4, 5, 7):
        raise ValueError("ac_min은 4, 5, 7 중 하나여야 합니다")
    return FilterConfig(
        ac_min=ac_min,
        exclude_3con=q.get("exclude_3con", ["0"])[0] == "1",
        exclude_prev3=q.get("exclude_prev3", ["0"])[0] == "1",
    )


def _game_info(numbers) -> dict:
    return {
        "numbers": list(numbers),
        "ac": ac_value(tuple(numbers)),
        "max_run": max_consecutive_run(tuple(numbers)),
    }


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, status: int = 200) -> None:
        self._send(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802 (http.server 규약)
        url = urlparse(self.path)
        q = parse_qs(url.query)
        try:
            if url.path == "/":
                html = (STATIC / "index.html").read_bytes()
                self._send(200, html, "text/html; charset=utf-8")
            elif url.path == "/history":
                html = (STATIC / "history.html").read_bytes()
                self._send(200, html, "text/html; charset=utf-8")
            elif url.path == "/api/history":
                self._json({"records": list(reversed(load_history()))})
            elif url.path == "/api/status":
                draws = load_draws()
                last = draws[-1] if draws else None
                self._json({"count": len(draws), "last": last})
            elif url.path == "/api/generate":
                n = int(q.get("n", ["5"])[0])
                if not 1 <= n <= 5:
                    raise ValueError("게임 수는 1~5 사이여야 합니다")
                cfg = _cfg_from_query(q)
                draws = load_draws()
                ctx = build_context(draws, cfg)
                history = load_history()
                games = generate(n, ctx, cfg, banned=generated_set(history))
                records = append(history, games, draws[-1]["no"] if draws else None, cfg)
                self._json({
                    "base": {"no": draws[-1]["no"], "date": draws[-1]["date"]} if draws else None,
                    "games": [{**_game_info(g.numbers), "attempts": g.attempts,
                               "id": r["id"], "created": r["created"]}
                              for g, r in zip(games, records)],
                })
            elif url.path == "/api/check":
                raw = q.get("numbers", [""])[0]
                nums = sorted(int(x) for x in raw.replace(",", " ").split())
                if len(nums) != 6 or len(set(nums)) != 6 or nums[0] < 1 or nums[-1] > 45:
                    raise ValueError("1~45 범위의 서로 다른 번호 6개를 입력하세요")
                cfg = _cfg_from_query(q)
                draws = load_draws()
                ctx = build_context(draws, cfg)
                combo = tuple(nums)
                hits = [d["no"] for d in draws if tuple(d["numbers"]) == combo]
                self._json({
                    **_game_info(combo),
                    "reasons": check_all(combo, ctx, cfg),
                    "history_hits": hits,
                })
            else:
                self._json({"error": "not found"}, 404)
        except (ValueError, RuntimeError) as e:
            self._json({"error": str(e)}, 400)

    def log_message(self, fmt, *args):  # 콘솔 소음 줄이기
        pass


def serve(port: int = 8645) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"로또 생성기 웹 UI: http://127.0.0.1:{port} (중지: Ctrl+C)")
    server.serve_forever()
