"""생성기: 과거 생성 조합(banned) 중복 방지 테스트."""
import unittest
from unittest.mock import patch

from lotto import generator
from lotto.filters import FilterConfig, HistoryContext
from lotto.generator import generate

CFG = FilterConfig()
CTX = HistoryContext()

BANNED = (1, 9, 17, 24, 33, 42)   # 필터는 통과하지만 이미 생성된 조합
FRESH = (3, 9, 17, 24, 33, 42)    # 필터 통과하는 새 조합


class TestBanned(unittest.TestCase):
    def test_banned_combo_is_rejected_and_redrawn(self):
        with patch.object(generator._rng, "sample",
                          side_effect=[list(BANNED), list(FRESH)]):
            games = generate(1, CTX, CFG, banned=frozenset({BANNED}))
        self.assertEqual(games[0].numbers, FRESH)
        self.assertEqual(games[0].attempts, 2)  # 1회는 banned로 기각

    def test_without_ban_same_combo_is_accepted(self):
        with patch.object(generator._rng, "sample", side_effect=[list(BANNED)]):
            games = generate(1, CTX, CFG)
        self.assertEqual(games[0].numbers, BANNED)


if __name__ == "__main__":
    unittest.main()
