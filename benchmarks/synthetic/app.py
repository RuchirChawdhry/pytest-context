import logging
import sys


def add(a, b):
    print(f"add({a}, {b})")
    return a + b


def divide(a, b):
    print(f"divide({a}, {b})")
    return a / b


def lookup(data, key):
    print(f"lookup({key})")
    print("synthetic stderr", file=sys.stderr)
    logging.getLogger("synthetic").warning("lookup key=%s", key)
    return data[key]


def wrapped_lookup(data, key):
    try:
        return lookup(data, key)
    except KeyError as exc:
        raise ValueError("lookup failed") from exc
