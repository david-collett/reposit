import logging

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, UPDATE_INTERVAL_DAY, UPDATE_INTERVAL_NOW, UPDATE_INTERVAL_MONTH
from .client import RepositClient, RepositAuthError

_LOGGER = logging.getLogger(__name__)

class RepositDayCoordinator(DataUpdateCoordinator):
    """Coordinator to fetch daily summary data."""

    def __init__(self, hass: HomeAssistant, client: RepositClient, user_key: str):
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_day",
            update_interval=UPDATE_INTERVAL_DAY,
        )
        self.client = client
        self.user_key = user_key

    async def _async_update_data(self):
        """Fetch data from API endpoint."""
        try:
            return await self.client.get_day_summary(self.user_key)
        except RepositAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except Exception as err:
            raise UpdateFailed(f"Error communicating with API: {err}")

class RepositNowCoordinator(DataUpdateCoordinator):
    """Coordinator to fetch real-time summary data."""

    def __init__(self, hass: HomeAssistant, client: RepositClient, user_key: str):
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_now",
            update_interval=UPDATE_INTERVAL_NOW,
        )
        self.client = client
        self.user_key = user_key

    async def _async_update_data(self):
        """Fetch data from API endpoint."""
        try:
            return await self.client.get_now_summary(self.user_key)
        except RepositAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except Exception as err:
            raise UpdateFailed(f"Error communicating with API: {err}")

class RepositMonthCoordinator(DataUpdateCoordinator):
    """Coordinator to fetch monthly baseline data."""

    def __init__(self, hass: HomeAssistant, client: RepositClient, user_key: str):
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_month",
            update_interval=UPDATE_INTERVAL_MONTH,
        )
        self.client = client
        self.user_key = user_key

    async def _async_update_data(self):
        """Fetch data from API endpoint."""
        try:
            return await self.client.get_month_baseline()
        except RepositAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except Exception as err:
            raise UpdateFailed(f"Error communicating with API: {err}")
