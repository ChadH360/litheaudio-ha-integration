"""Number entities for Lithe Audio DSP controls."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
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
    DSP_BASS_FIELD,
    DSP_EQ_BANDS,
    DSP_MID_FIELD,
    DSP_TREBLE_FIELD,
    IO1_EQ_BANDS,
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

    entities: list[NumberEntity] = []
    if c["eq_select"]:
        if product == PRODUCT_IO1:
            entities.extend(
                LitheEqBandNumber(
                    coordinator,
                    entry,
                    name,
                    state_attr,
                    field,
                    unique_key=unique_key,
                    minimum=-6,
                    maximum=6,
                    lock_to_normal=False,
                )
                for name, state_attr, field, unique_key in IO1_EQ_BANDS
            )
        else:
            entities.extend((
                LitheEqBandNumber(
                    coordinator, entry, "Treble", "dsp_treble",
                    DSP_TREBLE_FIELD,
                ),
                LitheEqBandNumber(
                    coordinator, entry, "Mid", "dsp_mid", DSP_MID_FIELD,
                ),
                LitheEqBandNumber(
                    coordinator, entry, "Bass", "dsp_bass", DSP_BASS_FIELD,
                ),
            ))

    if entities:
        async_add_entities(entities)


class _LitheBaseNumber(CoordinatorEntity[LitheAudioCoordinator], NumberEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: LitheAudioCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._client = coordinator.client

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(identifiers={(DOMAIN, self._entry.data["host"])})

    @property
    def available(self) -> bool:
        return self._client.state.connected

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()


class LitheEqBandNumber(_LitheBaseNumber, RestoreEntity):
    """One of the three signed EQ bands carried by DSP sub-MB 0x09."""

    _attr_native_min_value = -5
    _attr_native_max_value = 5
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "dB"
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:equalizer"

    def __init__(
        self,
        coordinator,
        entry,
        name: str,
        state_attr: str,
        field: int,
        *,
        unique_key: str | None = None,
        minimum: int = -5,
        maximum: int = 5,
        lock_to_normal: bool = True,
    ):
        super().__init__(coordinator, entry)
        order = {
            "Treble": 2,
            "Mid": 3,
            "Bass": 4,
            "Treble Low 2 kHz": 2,
            "Treble Mid 4 kHz": 3,
            "Treble High 6 kHz": 4,
        }[name]
        label = f"EQ {name}" if name in {"Treble", "Mid", "Bass"} else name
        self._attr_name = audio_control_name(order, label)
        key = unique_key or name.lower()
        self._attr_unique_id = f"{entry.data['host']}_{entry.entry_id}_{key}"
        self._state_attr = state_attr
        self._field = field
        self._io1 = entry.data[CONF_PRODUCT] == PRODUCT_IO1
        self._minimum = minimum
        self._maximum = maximum
        self._lock_to_normal = lock_to_normal
        self._value = 0
        self._optimistic_until: float = 0.0

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # Do not restore LS10 EQ from HA recorder history. A remembered value
        # can differ from the speaker after a restart or an app-side change.
        # Keep the entity unavailable until live speaker feedback or a
        # successful local command establishes the current value.

    @property
    def available(self) -> bool:
        return (
            self._client.state.connected
            and getattr(self._client.state, self._state_attr, None) is not None
        )

    @property
    def native_value(self) -> float | None:
        import time
        if time.monotonic() < self._optimistic_until:
            return float(self._value)
        val = getattr(self._client.state, self._state_attr, None)
        if val is not None:
            return float(val)
        return None

    @property
    def native_min_value(self) -> float:
        return float(self._minimum)

    @property
    def native_max_value(self) -> float:
        return float(self._maximum)

    @property
    def extra_state_attributes(self) -> dict[str, bool]:
        """Expose preset ownership without distorting the displayed range."""
        locked = self._lock_to_normal and self._client.state.dsp_eq != 0
        return {"preset_locked": locked, "read_only": locked}

    async def async_set_native_value(self, value: float) -> None:
        import time
        if self._lock_to_normal and self._client.state.dsp_eq != 0:
            # Keep the preset-derived value and force any optimistic frontend
            # movement back to the speaker-confirmed position immediately.
            self.async_write_ha_state()
            return
        self._value = max(self._minimum, min(self._maximum, int(value)))
        self._optimistic_until = time.monotonic() + 5.0
        if self._io1:
            await self._client.async_io1_eq_command(self._field, self._value)
        else:
            await self._client.async_dsp_command(
                DSP_EQ_BANDS, self._value, self._field
            )
        self.async_write_ha_state()
