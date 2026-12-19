"""Time entities for Scent Diffuser."""
from __future__ import annotations

import logging
from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.const import EntityCategory
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
import homeassistant.helpers.entity_registry as er

from .const import DOMAIN, DeviceType
from .device import ScentDiffuserDevice
from .timer_entity import TIMER_SLOTS, ScentTechTimerEntity, timer_slots_for

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up time entities."""
    device: ScentDiffuserDevice = hass.data[DOMAIN][entry.entry_id]
    if device.device_type in (DeviceType.SCENTIMENT, DeviceType.AROMASOUND):
        return
    # Scent Tech has five independent timers instead of one window.
    if device.device_type == DeviceType.SCENT_TECH:
        async_add_entities(
            ScentTechTimerTime(device, slot, field)
            for slot in TIMER_SLOTS
            for field in ("start_minute", "stop_minute")
        )
        return

    # Read-only families (Hone Aroma, Scentiment, ...) have no schedule
    # window to show: the generic entities would display a fabricated one.
    entities: list[TimeEntity] = []
    if device.schedule_write_supported:
        entities += [
            DiffuserStartTime(device, entry),
            DiffuserEndTime(device, entry),
        ]
    else:
        # Read-only family: window entities from an older code version must
        # not linger as unavailable leftovers. Same self-heal pattern the
        # CY lock/lamp/fan cleanup uses in switch.py.
        unique_ids = {
            f"{device.unique_id}_start_time",
            f"{device.unique_id}_end_time",
        }
        registry = er.async_get(hass)
        for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
            if reg_entry.unique_id in unique_ids:
                _LOGGER.info(
                    "Removing %s: this family's schedule is read-only",
                    reg_entry.entity_id,
                )
                registry.async_remove(reg_entry.entity_id)
    # AI-Diffuser: the window of the slot in use, plus all six slots; the
    # same for an Aromely multi-schedule unit (timer_slots_for is empty for
    # the single-schedule ones).
    if device.device_type in (DeviceType.AI_DIFFUSER, DeviceType.AROMELY_ARO_MAX):
        entities.extend(
            ScentTechTimerTime(device, slot, field)
            for slot in timer_slots_for(device)
            for field in ("start_minute", "stop_minute")
        )
    async_add_entities(entities)


class DiffuserStartTime(TimeEntity):
    """Start time for the daily spray schedule."""

    _attr_has_entity_name = True
    _attr_name = "Start Time"
    _attr_icon = "mdi:clock-start"
    # Schedule plumbing: hidden by default.
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, device: ScentDiffuserDevice, entry: ConfigEntry) -> None:
        self._device = device
        self._attr_unique_id = f"{device.unique_id}_start_time"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, device.unique_id)},
        }
        device.register_state_callback(self._on_state_update)

    def _on_state_update(self) -> None:
        if self.hass is None:
            return
        self.async_write_ha_state()

    @property
    def native_value(self) -> time | None:
        if not self._device.schedule_window_read:
            return None
        return time(self._device.state.start_hour, self._device.state.start_minute)

    @property
    def available(self) -> bool:
        return self._device.available and not self._device.radar_mode_active

    async def async_set_value(self, value: time) -> None:
        """Set the start time and write schedule to device.

        This entity is only created when `schedule_write_supported` is
        True (see async_setup_entry), so `set_schedule_window`'s own
        read-only HomeAssistantError (`_require_schedule_write`) never
        reaches here. A `False` return below means the device-side write
        itself failed, not that the family is read-only — don't swap the
        two meanings back together if that gating is ever changed.
        """
        if not await self._device.set_schedule_window(
            value.hour, value.minute,
            self._device.state.end_hour, self._device.state.end_minute,
        ):
            raise HomeAssistantError(
                "The device refused the schedule write; the time was not changed"
            )


class DiffuserEndTime(TimeEntity):
    """End time for the daily spray schedule."""

    _attr_has_entity_name = True
    _attr_name = "End Time"
    _attr_icon = "mdi:clock-end"
    # Schedule plumbing: hidden by default.
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, device: ScentDiffuserDevice, entry: ConfigEntry) -> None:
        self._device = device
        self._attr_unique_id = f"{device.unique_id}_end_time"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, device.unique_id)},
        }
        device.register_state_callback(self._on_state_update)

    def _on_state_update(self) -> None:
        if self.hass is None:
            return
        self.async_write_ha_state()

    @property
    def native_value(self) -> time | None:
        if not self._device.schedule_window_read:
            return None
        return time(self._device.state.end_hour, self._device.state.end_minute)

    @property
    def available(self) -> bool:
        return self._device.available and not self._device.radar_mode_active

    async def async_set_value(self, value: time) -> None:
        """Set the end time and write schedule to device.

        See DiffuserStartTime.async_set_value: this entity only exists
        when `schedule_write_supported` is True, so a `False` return here
        means the write itself failed, not that the family is read-only.
        """
        if not await self._device.set_schedule_window(
            self._device.state.start_hour, self._device.state.start_minute,
            value.hour, value.minute,
        ):
            raise HomeAssistantError(
                "The device refused the schedule write; the time was not changed"
            )


class ScentTechTimerTime(ScentTechTimerEntity, TimeEntity):
    """Start or end time of one Scent Tech timer slot.

    The firmware rejects windows that cross midnight; split those over
    two slots.
    """

    def __init__(self, device: ScentDiffuserDevice, slot: int, field: str) -> None:
        start = field == "start_minute"
        super().__init__(device, slot, "start" if start else "end", "Start" if start else "End")
        self._field = field
        self._attr_icon = "mdi:clock-start" if start else "mdi:clock-end"

    @property
    def native_value(self) -> time | None:
        if self.timer is None:
            return None
        minute = getattr(self.timer, self._field)
        return time(minute // 60 % 24, minute % 60)

    async def async_set_value(self, value: time) -> None:
        await self._async_set_timer_fields(**{self._field: value.hour * 60 + value.minute})
