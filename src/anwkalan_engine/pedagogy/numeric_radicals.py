"""Bounded exact arithmetic for real, numeric square-root expressions.

The normal form maps each positive squarefree integer d to a rational
coefficient of sqrt(d); d=1 represents a rational number. Distinct squarefree
roots are linearly independent over the rationals, so comparing these maps is
exact. No floating-point approximation or symbolic domain assumption is used.

Supported: decimal literals, +, -, *, / by one radical term, integer powers
0..8, and square roots of nonnegative rational values. Variables, equations,
irrational radicands and divisors with multiple terms are deliberately rejected.
"""

from __future__ import annotations

import ast
from fractions import Fraction
from math import gcd, isqrt
import re


class NumericRadicalError(ValueError):
    """The expression is invalid, unsupported, or exceeds the work budget."""


RadicalSum = dict[int, Fraction]
_MAX_LENGTH = 1024
_MAX_TOKENS = 256
_MAX_DEPTH = 32
_MAX_TERMS = 32
_MAX_BITS = 256
_MAX_RADICAND = 10**12
_MAX_FACTOR_STEPS = 10000
_NUMBER = r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
_TOKEN = re.compile(rf"\s+|sqrt|{_NUMBER}|\*\*|[()+*/\-√]")
_NUMBER_TOKEN = re.compile(rf"{_NUMBER}\Z")


def _source(expression: str) -> str:
    if not expression or len(expression) > _MAX_LENGTH:
        raise NumericRadicalError("Expression trop longue ou vide.")
    text = expression.lower().translate(str.maketrans({
        "−": "-", "–": "-", "×": "*", "·": "*", "÷": "/",
        "²": "**2", "³": "**3", "^": "**", ",": ".",
    }))
    tokens = []
    offset = 0
    for match in _TOKEN.finditer(text):
        if match.start() != offset:
            raise NumericRadicalError("Symbole non pris en charge.")
        offset = match.end()
        token = match.group()
        if not token.isspace():
            tokens.append(token)
    if offset != len(text) or not tokens or len(tokens) > _MAX_TOKENS:
        raise NumericRadicalError("Expression non prise en charge.")
    if any(
        _NUMBER_TOKEN.fullmatch(left) and _NUMBER_TOKEN.fullmatch(right)
        for left, right in zip(tokens, tokens[1:])
    ):
        raise NumericRadicalError("Nombres adjacents sans opérateur.")

    # A bare √ consumes one number; parentheses explicitly delimit an expression.
    expanded = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token == "√":
            following = tokens[index + 1] if index + 1 < len(tokens) else ""
            if _NUMBER_TOKEN.fullmatch(following):
                expanded.extend(("sqrt", "(", following, ")"))
                index += 2
                continue
            if following != "(":
                raise NumericRadicalError("Racine sans radicande numérique.")
            token = "sqrt"
        expanded.append(token)
        index += 1

    result = []
    previous = ""
    depth = 0
    for token in expanded:
        number = bool(_NUMBER_TOKEN.fullmatch(token))
        if number and len(token) > 64:
            raise NumericRadicalError("Nombre trop grand.")
        previous_number = bool(_NUMBER_TOKEN.fullmatch(previous))
        if previous_number and number:
            raise NumericRadicalError("Nombres adjacents sans opérateur.")
        if (previous_number or previous == ")") and (
            token in ("sqrt", "(") or (previous == ")" and number)
        ):
            result.append("*")
        if token == "(":
            depth += 1
            if depth > _MAX_DEPTH:
                raise NumericRadicalError("Expression trop imbriquée.")
        elif token == ")":
            depth -= 1
            if depth < 0:
                raise NumericRadicalError("Parenthèses invalides.")
        result.append(token)
        previous = token
    if depth:
        raise NumericRadicalError("Parenthèses invalides.")
    # Preserve token boundaries: separate '*' tokens must not become '**'.
    return " ".join(result)


def _bounded(value: RadicalSum) -> RadicalSum:
    result = {root: coefficient for root, coefficient in value.items() if coefficient}
    if len(result) > _MAX_TERMS or any(
        root.bit_length() > _MAX_BITS
        or coefficient.numerator.bit_length() > _MAX_BITS
        or coefficient.denominator.bit_length() > _MAX_BITS
        for root, coefficient in result.items()
    ):
        raise NumericRadicalError("Expression trop complexe.")
    return result


def _add(left: RadicalSum, right: RadicalSum, sign: int = 1) -> RadicalSum:
    result = dict(left)
    for root, coefficient in right.items():
        result[root] = result.get(root, Fraction(0)) + sign * coefficient
    return _bounded(result)


def _multiply(left: RadicalSum, right: RadicalSum) -> RadicalSum:
    result: RadicalSum = {}
    for left_root, left_coefficient in left.items():
        for right_root, right_coefficient in right.items():
            # Both roots are squarefree; their common factors leave the radical.
            common = gcd(left_root, right_root)
            root = (left_root // common) * (right_root // common)
            result[root] = result.get(root, Fraction(0)) + (
                left_coefficient * right_coefficient * common
            )
    return _bounded(result)


def _rational(value: RadicalSum) -> Fraction:
    if not value:
        return Fraction(0)
    if set(value) != {1}:
        raise NumericRadicalError("Valeur rationnelle requise.")
    return value[1]


class _Parser:
    def __init__(self, source: str):
        self.source = source
        self.factor_steps = 0

    def square_parts(self, value: int) -> tuple[int, int]:
        if value > _MAX_RADICAND:
            raise NumericRadicalError("Radicande trop grand.")
        square = isqrt(value)
        if square * square == value:
            return square, 1
        outside, inside, divisor = 1, 1, 2
        while divisor * divisor <= value:
            self.factor_steps += 1
            if self.factor_steps > _MAX_FACTOR_STEPS:
                raise NumericRadicalError("Factorisation trop complexe.")
            power = 0
            while value % divisor == 0:
                value //= divisor
                power += 1
            outside *= divisor ** (power // 2)
            if power % 2:
                inside *= divisor
            divisor = 3 if divisor == 2 else divisor + 2
        return outside, inside * value

    def root(self, value: RadicalSum) -> RadicalSum:
        rational = _rational(value)
        if rational < 0:
            raise NumericRadicalError("Racine réelle requise.")
        if rational == 0:
            return {}
        numerator_outside, numerator_inside = self.square_parts(rational.numerator)
        denominator_outside, denominator_inside = self.square_parts(rational.denominator)
        # Reduced numerator/denominator are coprime, so the resulting root stays
        # squarefree; rationalize the denominator without an approximation.
        return _bounded({
            numerator_inside * denominator_inside: Fraction(
                numerator_outside, denominator_outside * denominator_inside
            ),
        })

    def evaluate(self, node: ast.AST, depth: int = 0) -> RadicalSum:
        if depth > _MAX_DEPTH:
            raise NumericRadicalError("Expression trop imbriquée.")
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            # The AST's float has already rounded; use the original decimal text.
            literal = ast.get_source_segment(self.source, node)
            return _bounded({1: Fraction(literal)})
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = self.evaluate(node.operand, depth + 1)
            return value if isinstance(node.op, ast.UAdd) else {
                root: -coefficient for root, coefficient in value.items()
            }
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "sqrt"
            and len(node.args) == 1
            and not node.keywords
        ):
            return self.root(self.evaluate(node.args[0], depth + 1))
        if isinstance(node, ast.BinOp):
            left = self.evaluate(node.left, depth + 1)
            right = self.evaluate(node.right, depth + 1)
            if isinstance(node.op, ast.Add):
                return _add(left, right)
            if isinstance(node.op, ast.Sub):
                return _add(left, right, -1)
            if isinstance(node.op, ast.Mult):
                return _multiply(left, right)
            if isinstance(node.op, ast.Div):
                if len(right) != 1:
                    raise NumericRadicalError("Diviseur nul ou non pris en charge.")
                root, coefficient = next(iter(right.items()))
                return _multiply(left, _bounded({root: 1 / (coefficient * root)}))
            if isinstance(node.op, ast.Pow):
                exponent = _rational(right)
                if exponent.denominator != 1 or not 0 <= exponent <= 8:
                    raise NumericRadicalError("Puissance non prise en charge.")
                result = {1: Fraction(1)}
                for _ in range(int(exponent)):
                    result = _multiply(result, left)
                return result
        raise NumericRadicalError("Expression numérique non prise en charge.")


def parse_numeric_radicals(expression: str) -> RadicalSum:
    """Return the exact bounded normal form, or raise NumericRadicalError."""
    source = _source(expression)
    try:
        tree = ast.parse(source, mode="eval")
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise NumericRadicalError("Expression illisible.") from exc
    if sum(1 for _ in ast.walk(tree)) > _MAX_TOKENS:
        raise NumericRadicalError("Expression trop complexe.")
    return _Parser(source).evaluate(tree.body)
