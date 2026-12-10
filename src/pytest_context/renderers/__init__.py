"""Dispatch complete reports without importing unused serializers."""

from functools import partial
from importlib import import_module


# Import only the requested renderer; Python caches the imported module.
def render_module(module, document):
    return import_module("." + module, __name__).render(document)


RENDERERS = {
    name: partial(render_module, module)
    for name, module in {
        "json": "json",
        "json-ctrf": "ctrf",
        "yaml": "yaml",
        "toml": "toml",
        "text": "text",
        "markdown": "markdown",
    }.items()
}
