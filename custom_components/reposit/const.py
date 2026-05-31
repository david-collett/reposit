from datetime import timedelta

DOMAIN = "reposit"

CONF_USERNAME = "username"
CONF_PASSWORD = "password"
CONF_USER_KEY = "user_key"

UPDATE_INTERVAL_DAY = timedelta(minutes=5)
UPDATE_INTERVAL_NOW = timedelta(seconds=15)
UPDATE_INTERVAL_MONTH = timedelta(hours=1)

BASE_URL = "https://api.repositpower.com/v2"
URL_LOGIN = f"{BASE_URL}/auth/login"
URL_ACCOUNT = f"{BASE_URL}/account/"

def get_day_summary_url(user_key: str) -> str:
    return f"{BASE_URL}/deployments/{user_key}/summary/day?enable_realtime=true"

def get_now_summary_url(user_key: str) -> str:
    return f"{BASE_URL}/deployments/{user_key}/summary/now?enable_realtime=true"
