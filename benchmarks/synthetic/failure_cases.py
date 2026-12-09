import logging

import pytest

from app import add, divide, lookup, wrapped_lookup


def test_scalar_assertion():
    actual = add(2, 3)
    assert actual == 6


def test_mapping_diff():
    actual = {"name": "Ada", "enabled": False}
    assert actual == {"name": "Ada", "enabled": True}


@pytest.mark.parametrize("a,b", [(8, 4), (9, 3), (10, 2)])
def test_repeated_failure(a, b):
    result = divide(a, b)
    assert result == 0


def test_exception():
    lookup({}, "missing")


def test_chained_exception():
    wrapped_lookup({}, "missing")


@pytest.fixture
def broken_setup():
    print("fixture setup")
    raise RuntimeError("synthetic setup error")


def test_setup(broken_setup):
    pass


@pytest.fixture
def broken_teardown():
    yield
    print("fixture teardown")
    logging.getLogger("synthetic").warning("teardown warning")
    raise RuntimeError("synthetic teardown error")


def test_teardown(broken_teardown):
    assert True
