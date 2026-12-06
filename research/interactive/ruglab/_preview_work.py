"""Cooperative cancellation for gallery calculations running off the kernel loop."""

from contextvars import ContextVar
from threading import Event

_cancelled: ContextVar[Event | None] = ContextVar("preview_cancelled", default=None)


class PreviewCancelled(Exception):
    """A preview request was superseded or canceled."""


def check_preview_cancelled():
    event = _cancelled.get()
    if event is not None and event.is_set():
        raise PreviewCancelled()


def run_preview_work(event, work, *args):
    token = _cancelled.set(event)
    try:
        check_preview_cancelled()
        result = work(*args)
        check_preview_cancelled()
        return result
    finally:
        _cancelled.reset(token)
