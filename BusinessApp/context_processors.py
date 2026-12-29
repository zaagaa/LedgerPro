import datetime

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import connections
from django.urls import resolve
from django.utils import timezone
from psycopg2 import OperationalError as Psycopg2OperationalError

from authentication.models import User
from BusinessApp.access import allowed_shops
from company.models import Company
from setting.models import Master_Setting, Setting


def is_db_configured():
    try:
        db = settings.DATABASES.get("default", {})
        if not all(db.get(k) for k in ['NAME', 'USER', 'PASSWORD', 'HOST', 'PORT']):
            return False
        connections['default'].ensure_connection()
        return True
    except (ImproperlyConfigured, Psycopg2OperationalError, Exception):
        return False


def url_name_to_title(request):
    try:
        url_name = resolve(request.path_info).url_name
        if url_name:
            title = url_name.replace('_', ' ').title()
        else:
            title = 'Untitled Page'
    except Exception:
        title = 'Page'

    return {'page_title': title}


def version_context(request):
    return {"VERSION": settings.VERSION}


def context_processor(request):
    if not is_db_configured():
        return {}

    if request.user.is_authenticated:
        context = {}

        try:
            if request.COOKIES.get('company_id') is None:
                CURRENT_COMPANY = Company.objects.get(id=request.user.company.id)
            else:
                CURRENT_COMPANY = Company.objects.get(id=request.COOKIES.get('company_id'))
        except:
            CURRENT_COMPANY = Company.objects.order_by('id').first()

        try:
            COMPANY_LIST = allowed_shops(request.user)
        except:
            COMPANY_LIST = ''

        try:
            COMPANY = CURRENT_COMPANY
            if COMPANY.tax_type == 'Gst':
                request.session["TAX_CODE_NAME"] = "Hsn"
            elif COMPANY.tax_type == 'Vat':
                request.session["TAX_CODE_NAME"] = "Commodity"
            else:
                request.session["TAX_CODE_NAME"] = "***"
        except:
            COMPANY = ''

        try:
            setting_data = {}
            setting_list = Setting.objects.filter(company_id=CURRENT_COMPANY.id)
            for data in setting_list:
                setting_data[data.setting] = data.value

            setting_list = Setting.objects.filter(company_id=None)
            for data in setting_list:
                setting_data[data.setting] = data.value

            context["SETTING"] = setting_data
            context["MONEY_DATA"] = f"{setting_data['currency_symbol']},{setting_data['currency_decimal']}"
        except:
            context["SETTING"] = {}
            context["MONEY_DATA"] = ""

        master, create = Master_Setting.objects.get_or_create(setting="master_id")

        context["COMPANY_LIST"] = COMPANY_LIST
        context["COMPANY"] = CURRENT_COMPANY
        context["TODAY"] = timezone.localtime().strftime("%d/%m/%Y")
        context["TODAY_PLAIN"] = timezone.localtime()
        context["CLIENT"] = master.value

        return context

    return {}
