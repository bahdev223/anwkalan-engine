import pytest
from anwkalan_engine.pedagogy.math_assessment import equivalent_math

@pytest.mark.parametrize("value", ["__import__('os')", "sin(x)", "1/0", "x/y"])
def test_unsupported_equal_text_not_verified(value):
    assert not equivalent_math(value, value, allow_text_fallback=False)

def test_legacy_text_fallback_unchanged():
    assert equivalent_math("__import__('os')", "__import__('os')")

@pytest.mark.parametrize("left,right", [("2*(x+1)","2*x+2"), ("3x+5=20","x=5"), ("sqrt(8)","2sqrt(2)")])
def test_supported_strict_equivalence(left,right):
    assert equivalent_math(left,right,allow_text_fallback=False)
