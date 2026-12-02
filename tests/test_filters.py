"""필터 8개 경계 사례 단위 테스트."""
import unittest

from lotto.filters import (
    FilterConfig,
    HistoryContext,
    ac_value,
    band_counts,
    check,
    check_all,
    max_consecutive_run,
    max_same_last_digit,
    rule1_history,
    rule2_consecutive,
    rule3_ac,
    rule4_band,
    rule5_last_digit,
    rule6_prev_overlap,
    rule7_special_set,
    rule8_cold,
)

CFG = FilterConfig()  # 기본: ac_min=5, 옵션 모두 OFF
CTX = HistoryContext()


class TestHelpers(unittest.TestCase):
    def test_ac_value_arithmetic_sequence_is_zero(self):
        self.assertEqual(ac_value((5, 10, 15, 20, 25, 30)), 0)
        self.assertEqual(ac_value((1, 2, 3, 4, 5, 6)), 0)

    def test_ac_value_known_four(self):
        # 차잇값 고유 9개 → AC=4
        self.assertEqual(ac_value((1, 11, 21, 31, 41, 45)), 4)

    def test_max_consecutive_run(self):
        self.assertEqual(max_consecutive_run((1, 2, 3, 10, 20, 30)), 3)
        self.assertEqual(max_consecutive_run((1, 3, 5, 7, 9, 11)), 1)

    def test_band_counts_boundary(self):
        # 10은 1~10 구간, 11은 11~20 구간, 41~45는 다섯 번째 구간
        self.assertEqual(band_counts((10, 11, 20, 21, 41, 45)), [1, 2, 1, 0, 2])

    def test_max_same_last_digit(self):
        self.assertEqual(max_same_last_digit((1, 11, 21, 31, 5, 9)), 4)


class TestRule2Consecutive(unittest.TestCase):
    def test_three_consecutive_allowed_by_default(self):
        self.assertIsNone(rule2_consecutive((1, 2, 3, 10, 20, 30), CFG))

    def test_four_consecutive_blocked(self):
        self.assertIsNotNone(rule2_consecutive((1, 2, 3, 4, 20, 30), CFG))

    def test_option_blocks_three_consecutive(self):
        cfg = FilterConfig(exclude_3con=True)
        self.assertIsNotNone(rule2_consecutive((1, 2, 3, 10, 20, 30), cfg))
        self.assertIsNone(rule2_consecutive((1, 2, 10, 20, 30, 40), cfg))


class TestRule3AC(unittest.TestCase):
    def test_ac4_blocked_at_default_min5(self):
        self.assertIsNotNone(rule3_ac((1, 11, 21, 31, 41, 45), CFG))

    def test_ac4_passes_at_min4(self):
        self.assertIsNone(rule3_ac((1, 11, 21, 31, 41, 45), FilterConfig(ac_min=4)))

    def test_arithmetic_sequence_blocked_at_every_min(self):
        for ac_min in (4, 5, 7):
            self.assertIsNotNone(rule3_ac((5, 10, 15, 20, 25, 30), FilterConfig(ac_min=ac_min)))


class TestRule4Band(unittest.TestCase):
    def test_five_in_one_band_blocked(self):
        self.assertIsNotNone(rule4_band((11, 13, 15, 17, 19, 30)))

    def test_four_in_one_band_passes(self):
        self.assertIsNone(rule4_band((11, 13, 15, 17, 30, 40)))


class TestRule5LastDigit(unittest.TestCase):
    def test_four_same_last_digit_blocked(self):
        self.assertIsNotNone(rule5_last_digit((1, 11, 21, 31, 5, 9)))

    def test_three_same_last_digit_passes(self):
        self.assertIsNone(rule5_last_digit((1, 11, 21, 5, 9, 30)))


class TestRule6PrevOverlap(unittest.TestCase):
    CTX = HistoryContext(last_draw=frozenset({1, 2, 3, 4, 5, 6}))

    def test_overlap4_blocked(self):
        self.assertIsNotNone(rule6_prev_overlap((1, 2, 3, 4, 20, 30), self.CTX, CFG))

    def test_overlap3_passes_by_default(self):
        self.assertIsNone(rule6_prev_overlap((1, 2, 3, 20, 30, 40), self.CTX, CFG))

    def test_overlap3_blocked_with_option(self):
        cfg = FilterConfig(exclude_prev3=True)
        self.assertIsNotNone(rule6_prev_overlap((1, 2, 3, 20, 30, 40), self.CTX, cfg))

    def test_no_history_passes(self):
        self.assertIsNone(rule6_prev_overlap((1, 2, 3, 4, 5, 6), HistoryContext(), CFG))


class TestRule7SpecialSet(unittest.TestCase):
    def test_all_primes_blocked(self):
        self.assertIsNotNone(rule7_special_set((2, 3, 5, 7, 11, 13)))

    def test_all_multiples_of_3_blocked(self):
        self.assertIsNotNone(rule7_special_set((3, 6, 9, 12, 15, 18)))

    def test_mixed_passes(self):
        self.assertIsNone(rule7_special_set((2, 3, 5, 7, 11, 12)))


class TestRule1And8(unittest.TestCase):
    def test_history_exact_match_blocked(self):
        ctx = HistoryContext(history_set=frozenset({(1, 5, 10, 20, 30, 40)}))
        self.assertIsNotNone(rule1_history((1, 5, 10, 20, 30, 40), ctx))
        self.assertIsNone(rule1_history((1, 5, 10, 20, 30, 41), ctx))

    def test_cold_subset_blocked(self):
        ctx = HistoryContext(cold_numbers=frozenset({1, 5, 10, 20, 30, 40, 44}))
        self.assertIsNotNone(rule8_cold((1, 5, 10, 20, 30, 40), ctx))
        self.assertIsNone(rule8_cold((1, 5, 10, 20, 30, 45), ctx))

    def test_empty_cold_set_passes(self):
        self.assertIsNone(rule8_cold((1, 5, 10, 20, 30, 40), HistoryContext()))


class TestCheck(unittest.TestCase):
    def test_normal_combo_passes_everything(self):
        combo = (3, 9, 17, 24, 33, 42)  # AC=10, 몰림·연번·끝수 없음
        self.assertIsNone(check(combo, CTX, CFG))
        self.assertEqual(check_all(combo, CTX, CFG), [])

    def test_check_all_collects_multiple_reasons(self):
        reasons = check_all((1, 2, 3, 4, 5, 6), CTX, CFG)  # 6연번 + AC 0 + 구간 몰림
        self.assertGreaterEqual(len(reasons), 3)


if __name__ == "__main__":
    unittest.main()
