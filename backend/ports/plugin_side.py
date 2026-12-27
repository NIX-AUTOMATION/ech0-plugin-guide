"""ECH0's side of Guide, as far as its use cases use it (the plugin runtime's ctx, sdk/python/ech0_plugin)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol


class PluginSide(Protocol):
    data_dir: Any
    log: Any

    def call(self, contract: str, version: int, operation: str, arguments: dict | None = None) -> Any: ...

    def set_card(self, card: dict | None) -> Callable[[], None]: ...

    def add_tool(self, name: str, description: str, input_schema: dict, handler: Callable[[dict], Any], *,
                 read_only: bool = False, annotations: dict | None = None) -> Callable[[], None]: ...

    def add_instructions(self, text: str) -> Callable[[], None]: ...

    def on_event(self, event: str, handler: Callable[[dict], Any]) -> Callable[[], None]: ...
