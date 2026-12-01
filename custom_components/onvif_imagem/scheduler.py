"""Run per-video-source schedules inside the integration, without HA automations."""
import asyncio
from contextlib import suppress
from datetime import timedelta
import logging
import time

from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store

from .camera import discover_cameras
from .schedule import INTERVALS, SCHEDULES, is_due, record_outcome

LOGGER = logging.getLogger(__name__)
CHECK_INTERVAL = timedelta(minutes=1)


class ImagingScheduler:
    def __init__(self, hass, entry, controller):
        self.hass = hass
        self.entry = entry
        self.controller = controller
        self.store = Store(hass, 1, f"onvif_imagem.{entry.entry_id}.schedule", atomic_writes=True)
        self.records = {}
        self._unsub = None
        self._task = None
        self._stopping = False

    async def start(self):
        stored = await self.store.async_load() or {}
        self.records = stored.get("records", {})
        self._unsub = async_track_time_interval(
            self.hass, self._tick, CHECK_INTERVAL, name="ONVIF Image Control",
            cancel_on_shutdown=True,
        )

    async def stop(self):
        self._stopping = True
        if self._unsub is not None:
            self._unsub()
            self._unsub = None
        if self._task is not None and self._task is not asyncio.current_task():
            task = self._task
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    def _rule_is_current(self, key, rule):
        current = self.entry.options.get(SCHEDULES, {}).get(key)
        return not self._stopping and current == rule

    async def _save(self):
        await self.store.async_save({"records": dict(self.records)})

    async def _tick(self, _now):
        # Slow/offline devices must not spawn overlapping scheduled runs.
        if self._stopping or self._task is not None:
            return
        self._task = asyncio.current_task()
        try:
            rules = dict(self.entry.options.get(SCHEDULES, {}))
            obsolete = set(self.records) - set(rules)
            for key in obsolete:
                del self.records[key]
            if obsolete:
                await self._save()
            due = [(key, rule) for key, rule in rules.items()
                   if is_due(rule, self.records.get(key), time.time())]
            if not due:
                return
            cameras = discover_cameras(self.hass)
            for key, rule in due:
                if not self._rule_is_current(key, rule):
                    continue
                camera = cameras.get(key)
                success = False
                try:
                    if camera is None:
                        raise LookupError("Video source unavailable")
                    result = await self.controller.execute(
                        camera.entity_id, rule["targets"], expected_key=key,
                        guard=lambda: self._rule_is_current(key, rule),
                    )
                    if result is None:
                        continue
                    success = result.get("confirmado") is True
                    if success and result.get("alterado"):
                        LOGGER.info("Restored imaging settings for %s", camera.entity_id)
                except Exception as err:
                    # One unavailable camera must never stop other cameras.
                    LOGGER.warning("Scheduled imaging check failed for %s (%s); will retry",
                                   camera.entity_id if camera else rule.get("name", "ONVIF camera"),
                                   type(err).__name__)
                if self._rule_is_current(key, rule):
                    self.records[key] = record_outcome(
                        rule, self.records.get(key), time.time(), success,
                    )
                    await self._save()
        except Exception:
            LOGGER.exception("ONVIF imaging scheduler failed; next tick will retry")
        finally:
            self._task = None
