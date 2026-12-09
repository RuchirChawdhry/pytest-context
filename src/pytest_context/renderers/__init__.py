"""Dispatch complete reports independently of pytest hooks."""

from . import ctrf, json, markdown, text, toml, yaml

RENDERERS = {
    "json": json.render,
    "json-ctrf": ctrf.render,
    "yaml": yaml.render,
    "toml": toml.render,
    "text": text.render,
    "markdown": markdown.render,
}
