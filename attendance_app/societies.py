import json
import os
import re
from dotenv import load_dotenv
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

load_dotenv()

from . import database


def get_active_societies():
    conn = database.get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT society_id, society_name, city, admin_whatsapp
        FROM societies
        WHERE UPPER(status) = 'ACTIVE'
        ORDER BY society_name
    """)
    societies = cursor.fetchall()
    cursor.close()
    conn.close()
    return societies

def get_active_flats(society_id):
    conn = database.get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT flat_number
        FROM society_flats
        WHERE society_id = %s AND is_active = TRUE
        ORDER BY flat_number
    """, (society_id,))
    flats = cursor.fetchall()
    cursor.close()
    conn.close()
    return [flat["flat_number"] for flat in flats]

def get_society_management_data():
    conn = database.get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT society_id, society_name, city, admin_whatsapp
        FROM societies
        WHERE UPPER(status) = 'ACTIVE'
        ORDER BY society_name
    """)
    societies = cursor.fetchall()
    cursor.execute("""
        SELECT society_id, flat_number
        FROM society_flats
        WHERE is_active = TRUE
        ORDER BY society_id, flat_number
    """)
    flats = cursor.fetchall()
    cursor.close()
    conn.close()

    flats_by_society = {}
    for flat in flats:
        flats_by_society.setdefault(flat["society_id"], []).append(
            flat["flat_number"]
        )
    for society in societies:
        society["flats"] = flats_by_society.get(society["society_id"], [])
    return societies

def normalize_whatsapp_number(number):
    configured_number = (number or "").strip()
    if not re.fullmatch(r"[+0-9()\-\s]+", configured_number):
        raise ValueError("Enter an international WhatsApp number.")

    phone_number = re.sub(r"\D", "", configured_number)
    if not re.fullmatch(r"[1-9][0-9]{7,14}", phone_number):
        raise ValueError(
            "Enter a WhatsApp number with country code and 8 to 15 digits."
        )
    return phone_number

def send_resident_registration_notification(
    admin_whatsapp,
    resident_name,
    flat_number,
    society_name,
):
    access_token = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    template_name = os.getenv("WHATSAPP_TEMPLATE_NAME", "").strip()
    graph_api_version = os.getenv("WHATSAPP_GRAPH_API_VERSION", "").strip()
    template_language = os.getenv("WHATSAPP_TEMPLATE_LANGUAGE", "en_US").strip()
    if not all((access_token, phone_number_id, template_name, graph_api_version)):
        raise RuntimeError(
            "Configure the WhatsApp Cloud API access token, phone number ID, "
            "approved template name, and Graph API version."
        )
    if not re.fullmatch(r"v[0-9]+\.[0-9]+", graph_api_version):
        raise RuntimeError("Configure WHATSAPP_GRAPH_API_VERSION as vN.N.")

    recipient = normalize_whatsapp_number(admin_whatsapp)
    payload = {
        "messaging_product": "whatsapp",
        "to": recipient,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": template_language},
            "components": [{
                "type": "body",
                "parameters": [
                    {"type": "text", "text": resident_name},
                    {"type": "text", "text": flat_number},
                    {"type": "text", "text": society_name},
                ],
            }],
        },
    }
    request = Request(
        "https://graph.facebook.com/{}/{}/messages".format(
            graph_api_version,
            phone_number_id,
        ),
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer {}".format(access_token),
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            response.read()
    except HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            "WhatsApp Cloud API returned HTTP {}: {}".format(
                error.code,
                details,
            )
        ) from error

def build_society_request_whatsapp_url(society_name, city, requester_name):
    configured_number = os.getenv("SUPER_ADMIN_WHATSAPP", "").strip()
    if not re.fullmatch(r"[+0-9()\-\s]+", configured_number):
        raise RuntimeError(
            "Configure SUPER_ADMIN_WHATSAPP using an international phone number."
        )

    phone_number = re.sub(r"\D", "", configured_number)
    if not re.fullmatch(r"[1-9][0-9]{7,14}", phone_number):
        raise RuntimeError(
            "Configure SUPER_ADMIN_WHATSAPP with a country code and 8 to 15 digits."
        )

    message = (
        "Avenly society request\n"
        f"Society: {society_name}\n"
        f"City: {city or 'Not provided'}\n"
        f"Requested by: {requester_name}"
    )
    return "https://wa.me/{}?{}".format(
        phone_number,
        urlencode({"text": message}),
    )
