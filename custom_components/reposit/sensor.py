import logging

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity, RestoredExtraData
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import RepositDayCoordinator, RepositNowCoordinator, RepositMonthCoordinator
from .daily import DailyTotal

_LOGGER = logging.getLogger(__name__)

def _is_dropout(data: dict) -> bool:
    """Return True if the now summary looks like the API has no real data.

    During dropouts the battery SOC, battery power and house power are all
    reported as exactly zero at the same time.
    """
    for key in ("battery_soc", "battery", "house"):
        reading = data.get(key)
        if not isinstance(reading, dict) or reading.get("val") != 0:
            return False
    return True

async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up Reposit sensors."""
    coordinators = hass.data[DOMAIN][entry.entry_id]
    day_coord = coordinators["day_coordinator"]
    now_coord = coordinators["now_coordinator"]
    month_coord = coordinators["month_coordinator"]

    entities = []

    # Real-time sensors (Now data)
    SECTIONS = ["battery", "grid", "house", "solar"]
    
    for section in SECTIONS:
        # Now sensors
        entities.append(RepositPowerSensor(now_coord, section))
        entities.append(RepositStatusSensor(now_coord, section, "state"))
        entities.append(RepositStatusSensor(now_coord, section, "message"))
        
        # Day sensors
        if section in ["battery", "grid"]:
            entities.append(RepositEnergySensor(day_coord, f"{section}_positive"))
            entities.append(RepositEnergySensor(day_coord, f"{section}_negative"))
        else:
            entities.append(RepositEnergySensor(day_coord, section))

    # Add SOC for battery
    entities.append(RepositSOCSensor(now_coord, "battery"))

    # Add baseline sensors
    entities.append(RepositBaselineSensor(month_coord, "baseline", "Current Month Cap", "mdi:chart-bell-curve-cumulative"))
    entities.append(RepositBaselineSensor(month_coord, "house", "Current Month Usage", "mdi:home-lightning-bolt"))

    async_add_entities(entities)


class RepositBaseEntity(CoordinatorEntity, SensorEntity):
    """Base entity for Reposit sensors."""
    
    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.user_key)},
            name=f"Reposit {self.coordinator.user_key}",
            manufacturer="Reposit Power",
        )

class RepositEnergySensor(RepositBaseEntity, RestoreEntity):
    """Sensor for daily energy."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = "kWh"

    def __init__(self, coordinator: RepositDayCoordinator, section: str):
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.section = section
        self._total = DailyTotal()
        name_part = section.replace("_", " ").title()
        self._attr_name = f"Reposit {name_part} Energy Day"
        self._attr_unique_id = f"{coordinator.user_key}_{section}_energy_day"

        if "battery" in section:
            self._attr_icon = "mdi:battery-charging" if "negative" in section else "mdi:battery-arrow-down"
        elif "grid" in section:
            self._attr_icon = "mdi:transmission-tower-export" if "negative" in section else "mdi:transmission-tower-import"
        elif "house" in section:
            self._attr_icon = "mdi:home-lightning-bolt"
        elif "solar" in section:
            self._attr_icon = "mdi:solar-power"

    async def async_added_to_hass(self) -> None:
        """Restore the total from before a restart, then apply current data."""
        await super().async_added_to_hass()
        if last := await self.async_get_last_extra_data():
            self._total = DailyTotal(**last.as_dict())
        self._update_total()

    @property
    def extra_restore_state_data(self) -> ExtraStoredData:
        """Return the data to store across restarts."""
        return RestoredExtraData(self._total.as_dict())

    def _reading(self):
        """Return the latest value from the API."""
        api_data = self.coordinator.data or {}
        value = api_data.get("data", {}).get(self.section)
        return abs(value) if value is not None else None

    def _update_total(self) -> None:
        reading = self._reading()
        if reading is not None:
            self._total.update(reading, dt_util.now())

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle new data from the coordinator."""
        self._update_total()
        super()._handle_coordinator_update()

    @property
    def native_value(self):
        """Return the state of the sensor."""
        if self._reading() is None:
            return None
        return self._total.value

class RepositPowerSensor(RepositBaseEntity):
    """Sensor for real-time power."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "kW"

    def __init__(self, coordinator: RepositNowCoordinator, section: str):
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.section = section
        self._attr_name = f"Reposit {section.capitalize()} Power"
        self._attr_unique_id = f"{coordinator.user_key}_{section}_power"

        if "battery" in section:
            self._attr_icon = "mdi:battery-sync"
        elif "grid" in section:
            self._attr_icon = "mdi:transmission-tower"
        elif "house" in section:
            self._attr_icon = "mdi:home-lightning-bolt"
        elif "solar" in section:
            self._attr_icon = "mdi:solar-power"

    @property
    def native_value(self):
        """Return the state of the sensor."""
        api_data = self.coordinator.data or {}
        data = api_data.get("data", {})
        if _is_dropout(data):
            return None
        if self.section in data and isinstance(data[self.section], dict):
            val = data[self.section].get("val")
            # The API reports solar generation as negative
            if self.section == "solar" and val is not None:
                return 0 - val
            return val
        return None

class RepositStatusSensor(RepositBaseEntity):
    """Sensor for real-time status/message."""

    def __init__(self, coordinator: RepositNowCoordinator, section: str, field: str):
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.section = section
        self.field = field
        self._attr_name = f"Reposit {section.capitalize()} {field.capitalize()}"
        self._attr_unique_id = f"{coordinator.user_key}_{section}_{field}"

        if field == "state":
            self._attr_icon = "mdi:check-network-outline"
        elif field == "message":
            self._attr_icon = "mdi:message-alert-outline"

    @property
    def native_value(self):
        """Return the state of the sensor."""
        api_data = self.coordinator.data or {}
        data = api_data.get("data", {})
        if self.section in data and isinstance(data[self.section], dict):
            return data[self.section].get(self.field)
        return None

class RepositSOCSensor(RepositBaseEntity):
    """Sensor for battery State of Charge."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "%"

    def __init__(self, coordinator: RepositNowCoordinator, section: str):
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.section = section
        self._attr_name = f"Reposit {section.capitalize()} SOC"
        self._attr_unique_id = f"{coordinator.user_key}_{section}_soc"

    @property
    def native_value(self):
        """Return the state of the sensor."""
        api_data = self.coordinator.data or {}
        data = api_data.get("data", {})
        soc_key = f"{self.section}_soc"
        if soc_key in data and isinstance(data[soc_key], dict):
            val = data[soc_key].get("val")
            # The battery never really reports empty, so zero means no data
            if val:
                return val * 100
        return None

class RepositBaselineSensor(RepositBaseEntity):
    """Sensor for monthly baseline data."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = "kWh"

    def __init__(self, coordinator: RepositMonthCoordinator, field: str, name: str, icon: str):
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.field = field
        self._attr_name = f"Reposit {name}"
        self._attr_unique_id = f"{coordinator.user_key}_month_{field}"
        self._attr_icon = icon
        # Usage accumulates and resets monthly. The cap is a limit, not a meter.
        if field == "house":
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING

    @property
    def native_value(self):
        """Return the state of the sensor."""
        data = self.coordinator.data or {}
        return data.get(self.field)
