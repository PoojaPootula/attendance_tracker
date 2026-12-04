from email.message import EmailMessage
import os
import re
import smtplib
from dotenv import load_dotenv

load_dotenv()

from . import database

SUPER_ADMIN_EMAIL = os.getenv("SUPER_ADMIN_EMAIL").strip()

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

def send_society_request(society_name, city, requester_name, requester_email):
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_username = os.getenv("SMTP_USERNAME", "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "")
    sender = os.getenv("SMTP_FROM_EMAIL", smtp_username).strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    use_tls = os.getenv("SMTP_USE_TLS", "true").strip().lower() in {
        "1", "true", "yes", "on"
    }

    if not SUPER_ADMIN_EMAIL or not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        SUPER_ADMIN_EMAIL,
    ):
        raise RuntimeError("Configure a valid SUPER_ADMIN_EMAIL address.")
    if not smtp_host or not sender:
        raise RuntimeError("SMTP_HOST and SMTP_FROM_EMAIL must be configured.")
    if bool(smtp_username) != bool(smtp_password):
        raise RuntimeError("Configure both SMTP_USERNAME and SMTP_PASSWORD.")

    message = EmailMessage()
    message["Subject"] = "Society registration request"
    message["From"] = sender
    message["To"] = SUPER_ADMIN_EMAIL
    message["Reply-To"] = requester_email
    message.set_content(
        "A resident has requested to add a society.\n\n"
        f"Society: {society_name}\n"
        f"City: {city or 'Not provided'}\n"
        f"Requester: {requester_name}\n"
        f"Reply to: {requester_email}\n"
    )

    with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as smtp:
        if use_tls:
            smtp.starttls()
        if smtp_username:
            smtp.login(smtp_username, smtp_password)
        smtp.send_message(message)
