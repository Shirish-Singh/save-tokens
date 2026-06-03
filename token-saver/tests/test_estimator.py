import unittest

from core.estimator import effective_rate, cost, estimate_savings


class TestEstimator(unittest.TestCase):
    def test_rate_is_clamped(self):
        self.assertEqual(effective_rate(0.9, cap=0.35), 0.35)
        self.assertEqual(effective_rate(0.2, cap=0.35), 0.2)
        self.assertEqual(effective_rate("bad", cap=0.35), 0.2)

    def test_cost_uses_model_pricing(self):
        totals = {"input": 1_000_000, "output": 0, "cache_read": 0,
                  "cache_creation": 0, "model": "m"}
        pricing = {"m": {"input": 15, "output": 75, "cache_read": 1.5,
                         "cache_write": 18.75}}
        self.assertAlmostEqual(cost(totals, pricing), 15.0)

    def test_cost_falls_back_to_default(self):
        totals = {"input": 0, "output": 1_000_000, "cache_read": 0,
                  "cache_creation": 0, "model": "unknown"}
        pricing = {"default": {"input": 15, "output": 75, "cache_read": 1.5,
                               "cache_write": 18.75}}
        self.assertAlmostEqual(cost(totals, pricing), 75.0)

    def test_savings_subtracts_overhead_and_floors_at_zero(self):
        totals = {"output": 1000}
        sv = estimate_savings(totals, turns_active=2, verbosity_rate=0.2,
                              directive_tokens=100, cap=0.35)
        self.assertEqual(sv["saved_output_tokens"], 50)
        self.assertEqual(sv["directive_overhead_tokens"], 200)
        self.assertEqual(sv["rate"], 0.2)

    def test_savings_never_negative(self):
        sv = estimate_savings({"output": 10}, turns_active=100,
                              verbosity_rate=0.2, directive_tokens=100)
        self.assertEqual(sv["saved_output_tokens"], 0)


if __name__ == "__main__":
    unittest.main()
