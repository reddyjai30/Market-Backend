from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class ParserPlugin(ABC):
    name: str = "base"

    @abstractmethod
    def applies(self, url: str, text: str, parsed: dict) -> bool:
        raise NotImplementedError

    @abstractmethod
    def enrich(self, url: str, text: str, parsed: dict, **kwargs: Any) -> dict:
        raise NotImplementedError
