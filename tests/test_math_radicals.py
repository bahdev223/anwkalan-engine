"""Exact numeric radical comparisons, independent of Django/database state."""

from unittest import TestCase

from anwkalan_engine.pedagogy.math_assessment import equivalent_math


class NumericRadicalEquivalenceTest(TestCase):
    def test_square_factors_and_notations_are_equivalent(self):
        for left, right in (
            ("√50", "5√2"),
            ("sqrt(50)", "5*sqrt(2)"),
            ("√(50)", "5 sqrt(2)"),
            ("sqrt(36)", "6"),
            ("sqrt(0)", "0"),
            ("sqrt(0)", 0),
        ):
            with self.subTest(left=left, right=right):
                self.assertTrue(equivalent_math(left, right))
                self.assertTrue(equivalent_math(right, left))

    def test_signs_sums_products_and_integer_powers_are_exact(self):
        for left, right in (
            ("-√50", "-5√2"),
            ("√8 + √18", "5√2"),
            ("√2√8", "4"),
            ("(√2+√3)(√2-√3)", "-1"),
            ("(1+sqrt(2))^2", "3+2√2"),
            ("(sqrt(2))²", "2"),
            ("sqrt(2)-sqrt(2)", "0"),
            ("sqrt(4+5)", "3"),
        ):
            with self.subTest(left=left, right=right):
                self.assertTrue(equivalent_math(left, right))

    def test_rational_radicands_and_single_radical_divisors(self):
        for left, right in (
            ("sqrt(1/2)", "sqrt(2)/2"),
            ("sqrt(8/9)", "2*sqrt(2)/3"),
            ("sqrt(0.25)", "1/2"),
            ("sqrt(0,25)", "0.5"),
            ("1/sqrt(2)", "sqrt(2)/2"),
            ("sqrt(6)/sqrt(3)", "sqrt(2)"),
        ):
            with self.subTest(left=left, right=right):
                self.assertTrue(equivalent_math(left, right))

    def test_unequal_values_and_close_decimal_approximations_are_rejected(self):
        for left, right in (
            ("sqrt(50)", "5*sqrt(3)"),
            ("-sqrt(50)", "5*sqrt(2)"),
            ("sqrt(2)+sqrt(3)", "sqrt(5)"),
            ("sqrt(2)", "1.4142135623730951"),
            ("sqrt(1)", "1.00000000000000000001"),
            ("sqrt(1)-1.00000000000000000001", "0"),
        ):
            with self.subTest(left=left, right=right):
                self.assertFalse(equivalent_math(left, right))

    def test_unsupported_or_invalid_radicals_never_match_by_text(self):
        for expression in (
            "sqrt(x^2)",
            "sqrt(-1)",
            "sqrt(2)=sqrt(2)",
            "sqrt(sqrt(2))",
            "1/(sqrt(2)+sqrt(3))",
            "sqrt(2)/0",
            "sqrt(2) / (sqrt(2)-sqrt(2))",
            "sqrt(2)^-1",
            "sqrt(2)^0.5",
            "sqrt(2,3,4)",
            "√2.3.4",
            "sqrt(2) * * 2",
            "sqrt(2).__class__",
            "__import__('os').system('true')+sqrt(2)",
            "sqrt(2) or 1",
            "sqrt()",
            "sqrt(2",
        ):
            with self.subTest(expression=expression):
                self.assertFalse(equivalent_math(expression, expression))

    def test_large_or_deep_radical_expressions_are_bounded(self):
        for expression in (
            "sqrt(" + "9" * 1000 + ")",
            "(" * 80 + "sqrt(2)" + ")" * 80,
            "sqrt(2)" + "+1" * 200,
            "sqrt(999999999989)",
            "sqrt(2)^999999",
            "(sqrt(2)+sqrt(3)+sqrt(5)+sqrt(7)+sqrt(11)+sqrt(13)+sqrt(17))^8",
        ):
            with self.subTest(expression=expression[:80]):
                self.assertFalse(equivalent_math(expression, expression))

    def test_existing_polynomials_and_equations_still_work(self):
        self.assertTrue(equivalent_math("2(x-1)^2-1", "2*x^2-4*x+1"))
        self.assertTrue(equivalent_math("x=2", "2*x=4"))
        self.assertTrue(equivalent_math("1/2", "0.5"))
        self.assertFalse(equivalent_math("x=2", "x=3"))
