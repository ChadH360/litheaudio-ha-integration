"""Select entities for Lithe Audio DSP selectors."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_PRODUCT,
    DATA_COORDINATOR,
    DOMAIN,
    DSP_EQ,
    EQ_PRESETS,
    IO1_EQ_PRESETS,
    PRODUCT_IO1,
    audio_control_name,
    caps,
)
from .coordinator import LitheAudioCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: LitheAudioCoordinator = hass.data[DOMAIN][entry.entry_id][
        DATA_COORDINATOR
    ]
    product = entry.data[CONF_PRODUCT]
    c = caps(product)

    entities: list[SelectEntity] = []
    if c["eq_select"]:
        entities.append(LitheEqSelect(coordinator, entry))

    if entities:
        async_add_entities(entities)


class _LitheBaseSelect(CoordinatorEntity[LitheAudioCoordinator], SelectEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: LitheAudioCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._client = coordinator.client
        options = getattr(self, "_attr_options", ())
        self._current: str = options[0] if options else ""

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(identifiers={(DOMAIN, self._entry.data["host"])})

    @property
    def available(self) -> bool:
        return self._client.state.connected

    @property
    def current_option(self) -> str | None:
        return self._current

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()


class LitheEqSelect(_LitheBaseSelect, RestoreEntity):
    """EQ Preset selector."""

    _attr_name = audio_control_name(1, "EQ Preset")
    _attr_options = EQ_PRESETS
    _attr_icon = "mdi:equalizer"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_options = (
            IO1_EQ_PRESETS
            if entry.data[CONF_PRODUCT] == PRODUCT_IO1
            else EQ_PRESETS
        )
        self._io1 = entry.data[CONF_PRODUCT] == PRODUCT_IO1
        self._attr_unique_id = f"{entry.data['host']}_{entry.entry_id}_eq"
        self._current = self._attr_options[0]
        self._optimistic_until: float = 0.0

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # Never present recorder history as current speaker state. Several
        # LS10 firmware builds omit EQ from startup reports; those controls
        # must remain unavailable until genuine feedback or a successful
        # local command establishes the value.

    @property
    def available(self) -> bool:
        return (
            self._client.state.connected
            and isinstance(self._client.state.dsp_eq, int)
        )

    @property
    def current_option(self) -> str:
        import time
        if time.monotonic() >= self._optimistic_until:
            value = getattr(self._client.state, "dsp_eq", None)
            if isinstance(value, int) and 0 <= value < len(self._attr_options):
                return self._attr_options[value]
        return None

    async def async_select_option(self, option: str) -> None:
        import time
        idx = self._attr_options.index(option) if option in self._attr_options else 0
        self._current = option
        self._optimistic_until = time.monotonic() + 5.0
        if self._io1:
            await self._client.async_io1_preset_command(idx)
        else:
            await self._client.async_dsp_command(DSP_EQ, idx)
        self.async_write_ha_state()
