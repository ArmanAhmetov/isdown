import hashlib
import os

FILE_JSON = "/app/IsDown_alerts/actual_components.json"
LOG_FILE = '/app/IsDown_alerts/isdown.log'
GET_SERVICE_HOOK = 'https://isdown.app/api/v2/services'
PROXY = 'http://animals.search.yandex.net:4000/'
BOT_TOKEN = os.environ['ISDOWNALERTSBOT_TOKEN']
CHAT_ID = os.environ['CHAT_ID']
TOKEN_API_ISDOWN = os.environ['TOKEN_API_ISDOWN']
SELF_SECRET = os.environ['SELF_SECRET']
