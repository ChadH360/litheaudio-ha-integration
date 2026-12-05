"""Record what Home Assistant's event loop is doing if it freezes.

On 4 and 5 Dec 2026 Home Assistant's event loop froze within seconds of losing
its network, logged nothing, and was killed for running out of memory. The
Profiler runs on the same loop, so it could not capture the cause.

This uses ``faulthandler.dump_traceback_later``, which runs on a C-level
watchdog thread and needs neither the event loop nor the GIL. A loop callback
re-arms the timer every second; if the loop stops running for FREEZE_SECONDS,
the stacks of all threads are written to ``lithe_audio_freeze_trace.txt`` in
the config folder. Nothing is written while the loop is healthy.
"""
from __future__ import annotations

import datetime
import faulthandler
import logging

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

FREEZE_SECONDS = 10
FILENAME = "lithe_audio_freeze_trace.txt"
_DATA_KEY = "lithe_audio_freeze_recorder"


class FreezeRecorder:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._file = None
        self._handle = None

    async def async_start(self) -> None:
        path = self.hass.config.path(FILENAME)

        def _open():
            f = open(path, "a", buffering=1, encoding="utf-8")
            f.write(
                f"\n=== Lithe Audio freeze recorder armed "
                f"{datetime.datetime.now().isoformat(timespec='seconds')} ===\n"
            )
            return f

        self._file = await self.hass.async_add_executor_job(_open)
        self._rearm()
        _LOGGER.debug("Freeze recorder armed (%s s) -> %s", FREEZE_SECONDS, path)

    def _rearm(self) -> None:
        if self._file is None:
            return
        faulthandler.dump_traceback_later(
            FREEZE_SECONDS, repeat=False, file=self._file, exit=False
        )
        self._handle = self.hass.loop.call_later(1.0, self._rearm)

    async def async_stop(self) -> None:
        if self._handle is not None:
            self._handle.cancel()
            self._handle = None
        faulthandler.cancel_dump_traceback_later()
        f, self._file = self._file, None
        if f is not None:
            await self.hass.async_add_executor_job(f.close)


async def async_start(hass: HomeAssistant) -> None:
    if _DATA_KEY in hass.data:
        return
    recorder = FreezeRecorder(hass)
    hass.data[_DATA_KEY] = recorder
    try:
        await recorder.async_start()
    except Exception as err:  # never block the integration over diagnostics
        hass.data.pop(_DATA_KEY, None)
        _LOGGER.warning("Freeze recorder not started: %s", err)


async def async_stop(hass: HomeAssistant) -> None:
    recorder = hass.data.pop(_DATA_KEY, None)
    if recorder is not None:
        await recorder.async_stop()
