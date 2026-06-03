import unittest
from core.directive import DIRECTIVE_TEMPLATE


class TestDirective(unittest.TestCase):
    def test_has_priority_ordering(self):
        self.assertIn("Correctness > Completeness > Conciseness", DIRECTIVE_TEMPLATE)

    def test_has_error_carveout(self):
        self.assertIn("error", DIRECTIVE_TEMPLATE.lower())

    def test_is_short(self):
        self.assertLess(len(DIRECTIVE_TEMPLATE), 800)


if __name__ == "__main__":
    unittest.main()
