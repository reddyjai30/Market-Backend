from __future__ import annotations

from app.parsers.plugins.base import ParserPlugin


class DefaultParserPlugin(ParserPlugin):
    name = "default"

    def applies(self, url: str, text: str, parsed: dict) -> bool:
        return True

    def enrich(self, url: str, text: str, parsed: dict) -> dict:
        parsed.setdefault("parser_plugin", self.name)
        return parsed
