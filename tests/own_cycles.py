#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Collect the reference cycles one test leaves, and read no object older than it.

A clip's animation sits in a reference cycle, so only the garbage collector
frees it, and matplotlib warns when it frees one that was never rendered. A
test that builds one collects it before it ends, under its own filter, or the
warning reaches a test of another module and fails it there.

A plain ``gc.collect()`` for that reads every object the process holds, and a
worker that has run the guards holds millions of them. The tests of
``tests/test_clip_frame_audit.py`` took 2 s to 8 s each on the Linux runners
and up to 77 s on the macOS ones, which have less memory: 9 to 30 minutes of a
macOS run, as long for a test that draws nothing as for one that audits a clip
(2026-12-29). :func:`collecting_own_cycles` sets the older objects aside first
(:func:`gc.freeze`), so the collection reads what the test made.
"""

from __future__ import annotations

import contextlib
import gc
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator


@contextlib.contextmanager
def collecting_own_cycles() -> Iterator[None]:
    """Collect, on the way out, the cycles made inside the block, and those alone.

    Every ``gc.collect()`` inside the block reads the objects made since it
    was entered too. The older objects go back to the collector at the end,
    whatever the block raised.
    """
    gc.freeze()
    try:
        yield
    finally:
        gc.collect()
        gc.unfreeze()
