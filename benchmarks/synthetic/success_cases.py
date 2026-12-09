import pytest

from app import add, divide, lookup


def test_add():
    assert add(2, 3) == 5


@pytest.mark.parametrize("a,b,expected", [(8, 4, 2), (9, 3, 3)])
def test_divide(a, b, expected):
    assert divide(a, b) == expected


def test_lookup():
    assert lookup({"name": "Ada"}, "name") == "Ada"
