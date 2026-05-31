import logging
import aiohttp

from .const import URL_LOGIN, URL_ACCOUNT, get_day_summary_url, get_now_summary_url

_LOGGER = logging.getLogger(__name__)

class RepositAuthError(Exception):
    pass

class RepositClient:
    def __init__(self, username, password, session: aiohttp.ClientSession):
        self._username = username
        self._password = password
        self._session = session
        self._token = None

    async def login(self):
        """Authenticate and get a new bearer token."""
        _LOGGER.debug("Logging in to Reposit")
        resp = await self._session.post(
            URL_LOGIN,
            json={"username": self._username, "password": self._password}
        )
        if resp.status != 200:
            text = await resp.text()
            raise RepositAuthError(f"Login failed: {resp.status} {text}")
        
        data = await resp.json()
        self._token = data.get("access_token")
        if not self._token:
            raise RepositAuthError("No access_token found in login response")

    async def _request(self, method, url, **kwargs):
        if not self._token:
            await self.login()
        
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Bearer {self._token}"
        kwargs["headers"] = headers

        resp = await self._session.request(method, url, **kwargs)
        
        if resp.status == 401:
            _LOGGER.debug("Token expired or unauthorized, attempting to login again")
            await self.login()
            headers["Authorization"] = f"Bearer {self._token}"
            resp = await self._session.request(method, url, **kwargs)
            
        resp.raise_for_status()
        data = await resp.json()
        _LOGGER.debug("API Response from %s: %s", url, data)
        return data

    async def get_account(self):
        return await self._request("GET", URL_ACCOUNT)

    async def get_day_summary(self, user_key):
        return await self._request("GET", get_day_summary_url(user_key))

    async def get_now_summary(self, user_key):
        return await self._request("GET", get_now_summary_url(user_key))

    async def get_month_baseline(self):
        from datetime import datetime
        now = datetime.now()
        year_str = now.strftime("%Y")
        month_str = now.strftime("%m")
        url = f"https://api.repositpower.com/app/baseline?start={year_str}-{month_str}&period=month"
        return await self._request("GET", url)
