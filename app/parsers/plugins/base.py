from __future__ import annotations

from abc import ABC, abstractmethod


class ParserPlugin(ABC):
    name: str = "base"

    @abstractmethod
    def applies(self, url: str, text: str, parsed: dict) -> bool:
        raise NotImplementedError

    @abstractmethod
    def enrich(self, url: str, text: str, parsed: dict) -> dict:
        raise NotImplementedError
