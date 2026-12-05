from datetime import datetime
import os
import re
import uuid

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import generate_password_hash

from .. import database, services


bp = Blueprint("registration", __name__)

@bp.route('/societies/<int:society_id>/flats')
def society_flats(society_id):
    conn = database.get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT f.flat_number
        FROM societies s
        JOIN society_flats f ON f.society_id = s.society_id
        WHERE s.society_id = %s
            AND UPPER(s.status) = 'ACTIVE'
            AND f.is_active = TRUE
        ORDER BY f.flat_number
    """, (society_id,))
    flats = [row["flat_number"] for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    return jsonify(flats)

@bp.route('/register', methods=['GET', 'POST'])
def register():
    societies = services.get_active_societies()
    if request.method == "GET":
        return render_template(
            "register.html",
            societies=societies,
            flats=[],
        )

    name = request.form.get("name", "").strip()
    flat = request.form.get("flat", "").strip()
    society_id_value = request.form.get("society_id", "").strip()
    selected_society_id = society_id_value
    mobile = request.form.get("mobile", "").strip()
    password = request.form.get("password")
    resident_type = request.form.get("resident_type", "").strip()
    owner_name = request.form.get("owner_name", "").strip()
    owner_mobile = request.form.get("owner_mobile", "").strip()
    errors = []
    society_id = None
    flats = []

    if not name:
        errors.append("Enter your full name.")
    elif len(name) > 100:
        errors.append("Your name must be 100 characters or fewer.")

    try:
        society_id = int(society_id_value)
    except ValueError:
        errors.append("Choose a society from the list.")

    active_society_ids = {society["society_id"] for society in societies}
    if society_id is not None and society_id not in active_society_ids:
        errors.append("Choose an active society from the list.")
        society_id = None

    if society_id is not None:
        flats = services.get_active_flats(society_id)
        if flat not in flats:
            errors.append("Choose a flat from the list for your society.")

    if not re.fullmatch(r"[0-9]{7,15}", mobile):
        errors.append("Enter a mobile number with 7 to 15 digits.")

    if password is None:
        errors.append("Enter a password.")
    else:
        password_error = services.password_strength_error(password)
        if password_error:
            errors.append(password_error)

    if resident_type not in {"Owner", "Tenant"}:
        errors.append("Choose Owner or Tenant as your resident type.")
    elif resident_type == "Tenant":
        if not owner_name:
            errors.append("Enter the owner's name.")
        elif len(owner_name) > 100:
            errors.append("The owner's name must be 100 characters or fewer.")

        if not re.fullmatch(r"[0-9]{7,15}", owner_mobile):
            errors.append("Enter the owner's mobile number with 7 to 15 digits.")
    else:
        owner_name = None
        owner_mobile = None

    if errors:
        return render_template(
            "register.html",
            errors=errors,
            societies=societies,
            flats=flats,
            name=name,
            flat=flat,
            society_id=society_id,
            selected_society_id=selected_society_id,
            mobile=mobile,
            resident_type=resident_type,
            owner_name=owner_name,
            owner_mobile=owner_mobile,
        ), 400

    resident_id = str(uuid.uuid4())[:8].upper()
    password_hash = generate_password_hash(password)

    conn = database.get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO residents
        (
            resident_id,
            name,
            flat,
            mobile,
            password,
            resident_type,
            status,
            society_id,
            owner_name,
            owner_mobile
        )
        VALUES
        (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
    """,
    (
        resident_id,
        name,
        flat,
        mobile,
        password_hash,
        resident_type,
        "pending",
        society_id,
        owner_name,
        owner_mobile
    ))

    conn.commit()

    cursor.close()
    conn.close()

    selected_society = next(
        society for society in societies
        if society["society_id"] == society_id
    )
    notification_error = None
    try:
        services.send_resident_registration_notification(
            selected_society.get("admin_whatsapp"),
            name,
            flat,
            selected_society["society_name"],
        )
    except (RuntimeError, OSError, ValueError) as error:
        current_app.logger.error(
            "Could not notify the administrator about resident registration %s: %s",
            resident_id,
            error,
        )
        notification_error = (
            "The registration was saved, but we couldn't notify the society "
            "administrator. Please contact them directly."
        )

    if notification_error:
        flash(notification_error, "warning")
    else:
        flash(
            "Your registration is with the community team for review.",
            "success",
        )
    return redirect(url_for("registration.register"))

@bp.route('/request-society', methods=['POST'])
def request_society():
    society_name = request.form.get("society_name", "").strip()
    city = request.form.get("city", "").strip()
    requester_name = request.form.get("requester_name", "").strip()
    errors = []

    if not society_name:
        errors.append("Enter the society name.")
    elif len(society_name) > 100:
        errors.append("Society name must be 100 characters or fewer.")
    if len(city) > 100:
        errors.append("City must be 100 characters or fewer.")
    if not requester_name:
        errors.append("Enter your name.")
    elif len(requester_name) > 100:
        errors.append("Your name must be 100 characters or fewer.")
    request_values = {
        "society_name": society_name,
        "city": city,
        "requester_name": requester_name,
    }
    if errors:
        return render_template(
            "register.html",
            societies=services.get_active_societies(),
            flats=[],
            society_request_errors=errors,
            society_request_values=request_values,
        ), 400

    try:
        whatsapp_url = services.build_society_request_whatsapp_url(
            society_name,
            city,
            requester_name,
        )
    except RuntimeError as error:
        current_app.logger.error("Could not create society request link: %s", error)
        return render_template(
            "register.html",
            societies=services.get_active_societies(),
            flats=[],
            society_request_errors=[
                "WhatsApp requests are not configured. Please contact the administrator."
            ],
            society_request_values=request_values,
        ), 503

    return redirect(whatsapp_url)
