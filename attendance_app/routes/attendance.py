from datetime import datetime
import os
import re
import smtplib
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


bp = Blueprint("attendance", __name__)

@bp.route('/attendance', methods=['GET', 'POST'])
def get_details():
    results = []

    months = services.get_last_n_months(n=12)
    residents = []
    resident_message=""
    amenities = services.get_amenities()

    flat_search = request.args.get("flat_search", "").upper()
    if flat_search:
        residents = services.get_residents_by_flat(flat_search)

        if not residents:
            resident_message = (
                f"No approved residents found for Flat {flat_search}."
                f" Check the flat number or register as a new resident."
                )             

    if request.method == "POST":
        resident_id = request.form.get("resident_id")
        amenity_id_value = request.form.get("amenity_id", "").strip()
        action = request.form.get("action")

        if not all([resident_id, amenity_id_value, action]):
            return "Missing form data", 400

        try:
            amenity_id = int(amenity_id_value)
        except ValueError:
            return "Invalid amenity", 400

        resident = services.get_resident_details(resident_id)
        if resident is None:
            return "Resident not found", 404
        society_id = resident.get("society_id")
        if society_id is None:
            return "Resident is not associated with a society", 403
        amenity = services.get_amenity_details(
            amenity_id,
            society_id=society_id,
        )
        if amenity is None:
            return "Amenity not found", 404

        name = resident["name"]
        flat = resident["flat"]
        member_id = resident["resident_id"]
        purpose = amenity["amenity_name"]

        now = datetime.now()
        date = now.date()
        time = now.time()

        if action == "in":
            checkin_error = services.get_amenity_checkin_error(
                purpose,
                amenity_id,
                society_id=society_id,
            )
            if checkin_error:
                flash(checkin_error, "error")
                return redirect("/")
            row = [name, flat, member_id, purpose, date, time, amenity_id]
            services.write_to_sheet(row)
            return redirect("/")

        elif action == "out":
            services.update_out_time(time, member_id, purpose, name, amenity_id)
            return redirect("/")

    query = request.args.get("query")
    amenity = request.args.get("amenity")
    month = request.args.get("month")

    if query and amenity and month:
        results = services.search_in_sheet(query, amenity, month)

    return render_template(
        "home.html",
        results=results,
        months=months,
        residents=residents,
        flat_search=flat_search,
        resident_message=resident_message,
        amenities=amenities
    )

@bp.route('/quick-checkin', methods=['POST'])
def quick_checkin():
    resident_id = session.get("resident_id")
    purpose = request.form.get("amenity_name")
    amenity_id_value = request.form.get("amenity_id", "").strip()
    action = request.form.get("action")

    try:
        amenity_id = int(amenity_id_value) if amenity_id_value else None
    except ValueError:
        flash("Select a valid amenity.", "error")
        return redirect("/")

    #if not resident_id:
    #   return redirect('/login')

    resident = services.get_resident_details(resident_id)
    if resident is None:
        return "Resident not found", 404
    society_id = resident.get("society_id", session.get("society_id"))
    if society_id is None:
        flash("Your account is not associated with a society.", "error")
        return redirect("/")
    name = resident["name"]
    flat = resident["flat"]
    member_id = resident["resident_id"]
    purpose = purpose

    if amenity_id is not None:
        amenity = services.get_amenity_details(
            amenity_id,
            society_id=society_id,
        )
        if amenity is None:
            flash("This amenity is not available.", "error")
            return redirect("/")
        purpose = amenity["amenity_name"]

    if action == "in":
        checkin_error = services.get_amenity_checkin_error(
            purpose,
            amenity_id,
            society_id=society_id,
        )
        if checkin_error:
            flash(checkin_error, "error")
            return redirect("/")
        if amenity_id is None:
            amenity_id = services.get_active_amenity_id(
                purpose,
                society_id=society_id,
            )
        if amenity_id is None:
            flash("This amenity is not available.", "error")
            return redirect("/")
        now = datetime.now()
        row = [name, flat, member_id, purpose,
                now.date(), now.time(), amenity_id
            ]
        services.write_to_sheet(row)
    elif action == "out":
        now = datetime.now()
        services.update_out_time(now.time(), member_id, purpose, name, amenity_id)

    return redirect('/')

@bp.route('/checkin/<int:amenity_id>')
def qr_checkin(amenity_id):
    resident_id = session.get("resident_id")
    if not resident_id:
        return redirect(url_for(
            "auth.login",
            next=url_for("attendance.qr_checkin", amenity_id=amenity_id),
        ))

    resident = services.get_resident_details(resident_id)
    if resident is None:
        session.pop("resident_id", None)
        return redirect(url_for(
            "auth.login",
            next=url_for("attendance.qr_checkin", amenity_id=amenity_id),
        ))

    society_id = resident.get("society_id", session.get("society_id"))
    if society_id is None:
        return "Resident is not associated with a society", 403
    amenity = services.get_amenity_details(
        amenity_id,
        society_id=society_id,
    )
    if amenity is None:
        return "Amenity not found", 404

    amenity_name = amenity["amenity_name"]
    family_members = services.get_family_members(resident_id)
    active_members = services.get_active_members(
        resident_id,
        amenity_name,
        amenity_id,
    )
    active_names = {member["name"] for member in active_members}
    household_names = []
    for name in (
        [resident["name"]]
        + [member["member_name"] for member in family_members]
        + [member["name"] for member in active_members]
    ):
        if name and name not in household_names:
            household_names.append(name)

    def member_option(name):
        return {
            "name": name,
            "value": "Me" if name == resident["name"] else name,
        }

    available_members = [
        member_option(name)
        for name in household_names
        if name not in active_names
    ]
    checked_in_members = [
        member_option(name)
        for name in household_names
        if name in active_names
    ]

    return render_template(
        "qrcheckin.html",
        amenity_name=amenity_name,
        amenity_id=amenity_id,
        available_members=available_members,
        checked_in_members=checked_in_members,
        checkin_error=services.get_amenity_checkin_error(
            amenity_name,
            amenity_id,
            society_id=society_id,
        ),
    )