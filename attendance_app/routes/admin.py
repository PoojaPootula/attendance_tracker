from datetime import datetime
from io import BytesIO
import os
import re
import smtplib
import uuid

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
import qrcode
from qrcode.image.svg import SvgPathImage
from werkzeug.security import generate_password_hash

from .. import database, services


bp = Blueprint("admin", __name__)


def _pending_residents_for_admin():
    if session.get("is_super_admin"):
        return services.get_pending_residents()

    society_id = session.get("society_id")
    if society_id is None:
        return []
    return services.get_pending_residents(society_id)


@bp.route('/admin')
def admin():

    if not session.get("is_admin"):
        return redirect('/')

    residents = _pending_residents_for_admin()
    analytics = services.get_admin_analytics()
    announcement = services.get_current_announcement()
    society_id = (
        None if session.get("is_super_admin") else session.get("society_id")
    )
    amenity_settings = services.get_current_occupancy(
        include_inactive=True,
        society_id=society_id,
    )
    period = request.args.get("period", "last_30_days")
    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")
    attendance_filter_errors = []

    if period not in {"today", "last_7_days", "last_30_days", "custom"}:
        period = "last_30_days"
        attendance_filter_errors.append(
            "Invalid date filter; showing the last 30 days."
        )

    if period == "custom":
        try:
            parsed_start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
            parsed_end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
            if parsed_start_date > parsed_end_date:
                raise ValueError("Start date is after end date.")
            start_date = parsed_start_date.isoformat()
            end_date = parsed_end_date.isoformat()
        except ValueError:
            period = "last_30_days"
            attendance_filter_errors.append(
                "Enter a valid custom date range; showing the last 30 days."
            )

    attendance_dashboard = services.get_attendance_dashboard(
        period,
        start_date if period == "custom" else None,
        end_date if period == "custom" else None,
        request.args.get("amenity"),
    )
    if attendance_dashboard["amenity_error"]:
        attendance_filter_errors.append(attendance_dashboard["amenity_error"])
    society_management = (
        services.get_society_management_data()
        if session.get("is_super_admin")
        else []
    )

    return render_template(
        'admin.html',
        residents=residents,
        analytics=analytics,
        announcement=announcement,
        amenity_settings=amenity_settings,
        attendance_dashboard=attendance_dashboard,
        society_management=society_management,
        attendance_filter_error=" ".join(attendance_filter_errors),
        announcement_title_value=announcement["title"] if announcement else "",
        announcement_message_value=announcement["message"] if announcement else ""
    )

@bp.route('/admin/amenities/<int:amenity_id>/qr.svg')
def amenity_qr_code(amenity_id):
    if not session.get("is_admin"):
        return redirect('/')

    amenity = services.get_amenity_details(
        amenity_id,
        society_id=None if session.get("is_super_admin") else session.get("society_id"),
    )
    if amenity is None:
        return "Amenity not found", 404

    base_url = current_app.config.get("PUBLIC_BASE_URL") or request.url_root.rstrip("/")
    checkin_url = base_url + url_for(
        "attendance.qr_checkin",
        amenity_id=amenity_id,
    )
    qr_code = qrcode.QRCode(box_size=8, border=4)
    qr_code.add_data(checkin_url)
    qr_code.make(fit=True)
    image = qr_code.make_image(image_factory=SvgPathImage)
    output = BytesIO()
    image.save(output)

    return Response(
        output.getvalue(),
        mimetype="image/svg+xml",
        headers={"Cache-Control": "no-store"},
    )

@bp.route('/admin/societies', methods=['POST'])
def add_society():
    if not session.get("is_super_admin"):
        return redirect('/')

    society_name = request.form.get("society_name", "").strip()
    city = request.form.get("city", "").strip()
    admin_whatsapp = request.form.get("admin_whatsapp", "").strip()
    if not society_name or len(society_name) > 100 or len(city) > 100:
        flash("Enter a society name (up to 100 characters) and a valid city.", "error")
        return redirect(url_for('admin.admin') + '#societies-section')
    if admin_whatsapp:
        try:
            admin_whatsapp = services.normalize_whatsapp_number(admin_whatsapp)
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for('admin.admin') + '#societies-section')

    conn = database.get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT society_id
        FROM societies
        WHERE LOWER(TRIM(society_name)) = LOWER(%s)
            AND UPPER(status) = 'ACTIVE'
        LIMIT 1
    """, (society_name,))
    existing_society = cursor.fetchone()
    if existing_society:
        cursor.close()
        conn.close()
        flash("That society is already in the list.", "error")
        return redirect(url_for('admin.admin') + '#societies-section')

    cursor.execute("""
        INSERT INTO societies (society_name, city, admin_whatsapp, status)
        VALUES (%s, %s, %s, 'ACTIVE')
    """, (society_name, city or None, admin_whatsapp or None))
    conn.commit()
    cursor.close()
    conn.close()
    flash("Society added. Add its flats before residents register.", "success")
    return redirect(url_for('admin.admin') + '#societies-section')

@bp.route('/admin/societies/<int:society_id>/whatsapp', methods=['POST'])
def update_society_whatsapp(society_id):
    if not session.get("is_super_admin"):
        return redirect('/')

    admin_whatsapp = request.form.get("admin_whatsapp", "").strip()
    if admin_whatsapp:
        try:
            admin_whatsapp = services.normalize_whatsapp_number(admin_whatsapp)
        except ValueError as error:
            flash(str(error), "error")
            return redirect(url_for('admin.admin') + '#societies-section')

    conn = database.get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE societies
        SET admin_whatsapp = %s
        WHERE society_id = %s AND UPPER(status) = 'ACTIVE'
    """, (admin_whatsapp or None, society_id))
    updated = cursor.rowcount > 0
    conn.commit()
    cursor.close()
    conn.close()
    if updated:
        flash("Society administrator WhatsApp number saved.", "success")
    else:
        flash("The selected society could not be found.", "error")
    return redirect(url_for('admin.admin') + '#societies-section')

@bp.route('/admin/societies/<int:society_id>/flats', methods=['POST'])
def add_society_flat(society_id):
    if not session.get("is_super_admin"):
        return redirect('/')

    flat_number = request.form.get("flat_number", "").strip()
    if not flat_number or len(flat_number) > 20:
        flash("Enter a flat number with up to 20 characters.", "error")
        return redirect(url_for('admin.admin') + '#societies-section')

    conn = database.get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT society_id
        FROM societies
        WHERE society_id = %s AND UPPER(status) = 'ACTIVE'
        LIMIT 1
    """, (society_id,))
    if cursor.fetchone() is None:
        cursor.close()
        conn.close()
        flash("The selected society could not be found.", "error")
        return redirect(url_for('admin.admin') + '#societies-section')

    cursor.execute("""
        SELECT flat_id
        FROM society_flats
        WHERE society_id = %s AND LOWER(flat_number) = LOWER(%s)
        LIMIT 1
    """, (society_id, flat_number))
    if cursor.fetchone():
        cursor.close()
        conn.close()
        flash("That flat is already listed for this society.", "error")
        return redirect(url_for('admin.admin') + '#societies-section')

    cursor.execute("""
        INSERT INTO society_flats (society_id, flat_number)
        VALUES (%s, %s)
    """, (society_id, flat_number))
    conn.commit()
    cursor.close()
    conn.close()
    flash("Flat added.", "success")
    return redirect(url_for('admin.admin') + '#societies-section')

@bp.route('/admin/amenities/<int:amenity_id>', methods=['POST'])
def save_amenity_settings(amenity_id):
    if not session.get("is_admin"):
        return redirect('/')

    amenity = services.get_amenity_details(
        amenity_id,
        society_id=None if session.get("is_super_admin") else session.get("society_id"),
    )
    if amenity is None:
        flash("That amenity could not be found.", "error")
        return redirect(url_for('admin.admin') + '#amenities-section')

    capacity_value = request.form.get("max_capacity", "").strip()
    if capacity_value:
        try:
            max_capacity = int(capacity_value)
        except ValueError:
            flash("Capacity must be a positive whole number.", "error")
            return redirect(url_for('admin.admin') + '#amenities-section')
        if max_capacity < 1 or max_capacity > 2147483647:
            flash("Capacity must be between 1 and 2,147,483,647.", "error")
            return redirect(url_for('admin.admin') + '#amenities-section')
    else:
        max_capacity = amenity["max_capacity"]

    maintenance_mode = request.form.get("maintenance_mode") == "on"
    services.update_amenity_settings(amenity_id, max_capacity, maintenance_mode)
    flash("Amenity settings saved.", "success")
    return redirect(url_for('admin.admin') + '#amenities-section')

@bp.route('/admin/amenities', methods=['POST'])
def create_amenity():
    if not session.get("is_admin"):
        return redirect('/')

    amenity_name = request.form.get("amenity_name", "").strip()
    capacity_value = request.form.get("max_capacity", "").strip()

    if not amenity_name:
        flash("Enter an amenity name.", "error")
        return redirect(url_for('admin.admin') + '#amenities-section')
    if len(amenity_name) > 100:
        flash("Amenity names must be 100 characters or fewer.", "error")
        return redirect(url_for('admin.admin') + '#amenities-section')

    max_capacity = None
    if capacity_value:
        try:
            max_capacity = int(capacity_value)
        except ValueError:
            flash("Capacity must be a positive whole number.", "error")
            return redirect(url_for('admin.admin') + '#amenities-section')
        if max_capacity < 1 or max_capacity > 2147483647:
            flash("Capacity must be between 1 and 2,147,483,647.", "error")
            return redirect(url_for('admin.admin') + '#amenities-section')

    is_super_admin = session.get("is_super_admin")
    society_id = (
        request.form.get("society_id", "").strip()
        if is_super_admin
        else session.get("society_id")
    )
    if society_id is not None:
        try:
            society_id = int(society_id)
        except (TypeError, ValueError):
            society_id = None
    if society_id is None:
        flash("Choose the society that this amenity belongs to.", "error")
        return redirect(url_for('admin.admin') + '#amenities-section')

    if is_super_admin:
        active_society_ids = {
            society["society_id"] for society in services.get_active_societies()
        }
        if society_id not in active_society_ids:
            flash("Choose an active society for this amenity.", "error")
            return redirect(url_for('admin.admin') + '#amenities-section')
    elif society_id != session.get("society_id"):
        flash("Your account is not associated with a society.", "error")
        return redirect(url_for('admin.admin') + '#amenities-section')

    if not services.add_amenity(amenity_name, max_capacity, society_id):
        flash("That amenity already exists. Enable it from the amenity list if it is disabled.", "error")
        return redirect(url_for('admin.admin') + '#amenities-section')

    flash("Amenity added.", "success")
    return redirect(url_for('admin.admin') + '#amenities-section')

@bp.route('/admin/amenities/<int:amenity_id>/status', methods=['POST'])
def change_amenity_status(amenity_id):
    if not session.get("is_admin"):
        return redirect('/')

    amenity = services.get_amenity_details(
        amenity_id,
        society_id=None if session.get("is_super_admin") else session.get("society_id"),
    )
    if amenity is None:
        flash("That amenity could not be found.", "error")
        return redirect(url_for('admin.admin') + '#amenities-section')

    active_value = request.form.get("is_active")
    if active_value not in {"true", "false"}:
        flash("Choose whether to enable or disable this amenity.", "error")
        return redirect(url_for('admin.admin') + '#amenities-section')

    is_active = active_value == "true"
    if not is_active and amenity.get("is_active", True):
        occupancy = next(
            (
                item for item in services.get_current_occupancy(
                    include_inactive=True,
                    society_id=None if session.get("is_super_admin")
                    else session.get("society_id"),
                )
                if item["amenity_id"] == amenity_id
            ),
            None,
        )
        if occupancy and int(occupancy["count"] or 0) > 0:
            flash(
                "This amenity cannot be disabled while residents are checked in.",
                "error",
            )
            return redirect(url_for('admin.admin') + '#amenities-section')

    services.set_amenity_active(amenity_id, is_active)
    flash(
        "Amenity enabled." if is_active else "Amenity disabled.",
        "success",
    )
    return redirect(url_for('admin.admin') + '#amenities-section')

@bp.route('/admin/announcements', methods=['POST'])
def publish_announcement():
    if not session.get("is_admin"):
        return redirect('/')

    title = request.form.get("title", "").strip()
    message = request.form.get("message", "").strip()
    announcement_errors = []

    if not title:
        announcement_errors.append("Enter an announcement title.")
    elif len(title) > 200:
        announcement_errors.append("The title must be 200 characters or fewer.")

    if not message:
        announcement_errors.append("Enter an announcement message.")
    elif len(message) > 500:
        announcement_errors.append("The message must be 500 characters or fewer.")

    if announcement_errors:
        announcement = services.get_current_announcement()
        return render_template(
            'admin.html',
            residents=_pending_residents_for_admin(),
            analytics=services.get_admin_analytics(),
            announcement=announcement,
            amenity_settings=services.get_current_occupancy(
                include_inactive=True,
                society_id=None if session.get("is_super_admin")
                else session.get("society_id"),
            ),
            attendance_dashboard=services.get_attendance_dashboard("last_30_days"),
            attendance_filter_error=None,
            announcement_title_value=title,
            announcement_message_value=message,
            announcement_errors=announcement_errors
        ), 400

    services.save_announcement(title, message, session.get("resident_id"))
    return redirect(url_for('admin.admin') + '#announcements-section')

@bp.route('/admin/announcements/clear', methods=['POST'])
def remove_announcement():
    if not session.get("is_admin"):
        return redirect('/')

    services.clear_announcement()
    return redirect(url_for('admin.admin') + '#announcements-section')

@bp.route('/admin/residents')
@bp.route('/pending-residents')
def pending_residents():
    if not session.get("is_admin"):
        return redirect('/')

    residents = _pending_residents_for_admin()

    return render_template(
        'pending_residents.html',
        residents=residents
    )

@bp.route('/approve-resident/<resident_id>', methods=['POST'])
def approve_resident_route(resident_id):
    if not session.get("is_admin"):
        return redirect('/')

    society_id = (
        None if session.get("is_super_admin") else session.get("society_id")
    )
    if society_id is None and not session.get("is_super_admin"):
        flash("Your account is not associated with a society.", "error")
        return redirect(url_for('admin.admin') + '#residents-section')

    if not services.approve_resident(resident_id, society_id):
        flash("That resident is no longer pending or is from another society.", "error")
        return redirect(url_for('admin.admin') + '#residents-section')

    flash("Resident registration approved.", "success")
    return redirect(url_for('admin.admin') + '#residents-section')

@bp.route('/reject-resident/<resident_id>', methods=['POST'])
def reject_resident_route(resident_id):
    if not session.get("is_admin"):
        return redirect('/')

    society_id = (
        None if session.get("is_super_admin") else session.get("society_id")
    )
    if society_id is None and not session.get("is_super_admin"):
        flash("Your account is not associated with a society.", "error")
        return redirect(url_for('admin.admin') + '#residents-section')

    if services.reject_resident(resident_id, society_id):
        flash("Resident registration rejected.", "success")
    else:
        flash("That resident is no longer pending or could not be found.", "error")

    return redirect(url_for('admin.admin') + '#residents-section')

@bp.route('/admin/attendance/<int:attendance_id>/checkout', methods=['POST'])
def admin_checkout_attendance(attendance_id):
    if not session.get("is_admin"):
        return redirect('/')

    if services.close_open_attendance_by_id(attendance_id, datetime.now().time()):
        flash("The check-in was marked as checked out.", "success")
    else:
        flash(
            "That check-in is already closed or could not be found.",
            "error",
        )
    return redirect(url_for('admin.admin') + '#attendance-section')
