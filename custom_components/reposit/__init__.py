import logging
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.const import Platform
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN, CONF_USERNAME, CONF_PASSWORD, CONF_USER_KEY
from .client import RepositClient
from .coordinator import RepositDayCoordinator, RepositNowCoordinator, RepositMonthCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Reposit from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    username = entry.data[CONF_USERNAME]
    password = entry.data[CONF_PASSWORD]
    user_key = entry.data[CONF_USER_KEY]

    session = async_get_clientsession(hass)
    client = RepositClient(username, password, session)

    day_coordinator = RepositDayCoordinator(hass, client, user_key)
    now_coordinator = RepositNowCoordinator(hass, client, user_key)
    month_coordinator = RepositMonthCoordinator(hass, client, user_key)

    await day_coordinator.async_config_entry_first_refresh()
    await now_coordinator.async_config_entry_first_refresh()
    await month_coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = {
        "day_coordinator": day_coordinator,
        "now_coordinator": now_coordinator,
        "month_coordinator": month_coordinator,
    }

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok
