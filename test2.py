import os
import django



# ===============================
# DJANGO SETUP (FIRST!)
# ===============================
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "BusinessApp.settings")
django.setup()

# ===============================
# IMPORTS AFTER SETUP
# ===============================


from automation.models import Stock_Order_Brand_Setting, Stock_Order_Setting,Stock_Order_WhatsApp_Log
from purchase.models import Stock_Attribute, Stock

import requests
from collections import defaultdict
from math import ceil
from django.utils import timezone
from datetime import timedelta

from scheduler.views import create_auto_order_whatsapp_messages, send_aisensy_whatsapp_message

import requests

url = "https://apis.aisensy.com/project-apis/v1/project/6abc95d8af3b98d97e2825e1/messages"

payload = {
    "to": "919360927173",
    "type": "template",
    "template": {
        "language": {
            "policy": "deterministic",
            "code": "en"
        },
        "name": "welcome_msg_diwali",
        "components": [
            {
                "type": "header",
                "parameters": [
                    {
                        "type": "image",
                        "image": { "link": "https://d3jt6ku4g6z5l8.cloudfront.net/IMAGE/6abc95d8af3b98d97e2825e1/a465f4a9-861d-476d-8e14-394d22991f10_Kurinji%20Textiles%20Diwali%20Celebration1.png" }
                    }
                ]
            }
        ]
    }
}
headers = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "X-AiSensy-Project-API-Pwd": "215d4f4a4deed449ec110"
}

response = requests.post(url, json=payload, headers=headers)

print(response.json())