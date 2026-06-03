import unittest
from core.tokens import estimate_tokens


class TestEstimateTokens(unittest.TestCase):
    def test_empty_is_zero(self):
        self.assertEqual(estimate_tokens(""), 0)
        self.assertEqual(estimate_tokens(None), 0)

    def test_roughly_quarter_of_chars(self):
        self.assertEqual(estimate_tokens("x" * 40), 10)

    def test_minimum_one_for_nonempty(self):
        self.assertEqual(estimate_tokens("ab"), 1)


if __name__ == "__main__":
    unittest.main()
