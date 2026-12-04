from datetime import datetime
from dateutil.relativedelta import relativedelta
from werkzeug.security import check_password_hash, generate_password_hash
import hmac
import re

from . import database

def get_last_n_months(n):
    today = datetime.today().replace(day=1)
    months = []

    for i in range(n):
        date = today - relativedelta(months=i)
        months.append(date.strftime('%b_%Y'))

    return months

def is_password_hash(stored_password):
    parts = stored_password.split("$")
    return (
        len(parts) == 3
        and parts[0].split(":", 1)[0] in {"scrypt", "pbkdf2"}
    )

def verify_password(stored_password, password):
    if is_password_hash(stored_password):
        return check_password_hash(stored_password, password)

    # Legacy accounts stored plaintext passwords before password hashing.
    return hmac.compare_digest(stored_password, password)

def password_strength_error(password):
    if len(password) < 12:
        return "Use at least 12 characters for your password."
    if len(password) > 128:
        return "Your password must be 128 characters or fewer."

    character_types = (
        re.search(r"[a-z]", password),
        re.search(r"[A-Z]", password),
        re.search(r"[0-9]", password),
        re.search(r"[^A-Za-z0-9]", password),
    )
    if sum(match is not None for match in character_types) < 3:
        return (
            "Include at least 3 of these: lowercase letters, uppercase "
            "letters, numbers, and symbols."
        )

    return None

def authenticate_user(mobile, password):
    conn = database.get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                r.resident_id,
                r.name,
                r.flat,
                r.password,
                r.is_admin,
                r.is_super_admin,
                r.society_id,
                s.society_name
            FROM residents r
            LEFT JOIN societies s ON s.society_id = r.society_id
            WHERE r.mobile = %s AND r.status = 'approved'
        """, (mobile,))
        users = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    for user in users:
        stored_password = user["password"]
        if not stored_password or not verify_password(stored_password, password):
            continue

        if not is_password_hash(stored_password):
            upgraded_hash = generate_password_hash(password)
            upgrade_conn = database.get_db_connection()
            upgrade_cursor = upgrade_conn.cursor()
            try:
                upgrade_cursor.execute("""
                    UPDATE residents
                    SET password = %s
                    WHERE resident_id = %s AND password = %s
                """, (upgraded_hash, user["resident_id"], stored_password))
                upgrade_conn.commit()
            finally:
                upgrade_cursor.close()
                upgrade_conn.close()

        return user

    return None
