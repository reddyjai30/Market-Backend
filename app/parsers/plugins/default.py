from __future__ import annotations

from typing import Any

from app.parsers.plugins.base import ParserPlugin


class DefaultParserPlugin(ParserPlugin):
    name = "default"

    def applies(self, url: str, text: str, parsed: dict) -> bool:
        return True

    def enrich(self, url: str, text: str, parsed: dict, **kwargs: Any) -> dict:
        parsed.setdefault("parser_plugin", self.name)
        return parsed
