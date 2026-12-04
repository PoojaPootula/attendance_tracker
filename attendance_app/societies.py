import os
import re
from dotenv import load_dotenv
from urllib.parse import urlencode

load_dotenv()

from . import database


def get_active_societies():
    conn = database.get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT society_id, society_name, city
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
        SELECT society_id, society_name, city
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
