# -*- coding: utf-8 -*-
"""Chroni petle asyncio przed cofnieciem zegara."""
import asyncio

_orig = asyncio.base_events.BaseEventLoop.time
_last = [0.0]


def _safe(self):
    t = _orig(self)
    if t < _last[0]:
        return _last[0]
    _last[0] = t
    return t


asyncio.base_events.BaseEventLoop.time = _safe
