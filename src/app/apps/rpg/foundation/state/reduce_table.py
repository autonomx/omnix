"""Which function writes each change: the reducer's table. Each ``reduce_*.py`` says it beside the function, with
``@writes(TheChange)``; the reducer refuses to start with a change nobody writes, and here one written by two."""
from __future__ import annotations

from typing import Any, Callable, TypeVar

from .reduce_writer import _Writer

Handler = Callable[[_Writer, Any], None]
_Written = TypeVar("_Written", bound=Handler)

HANDLERS: dict[type, Handler] = {}


def writes(*kinds: type) -> Callable[[_Written], _Written]:
    """The decorated function writes these changes, and no other does."""
    def registered(handler: _Written) -> _Written:
        for kind in kinds:
            if kind in HANDLERS:
                raise TypeError(f"{kind.__name__} is written by {HANDLERS[kind].__name__} and {handler.__name__}")
            HANDLERS[kind] = handler
        return handler

    return registered


__all__ = ["HANDLERS", "Handler", "writes"]
