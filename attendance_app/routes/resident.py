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


bp = Blueprint("resident", __name__)


def _redirect_after_family_checkin(amenity_id=None):
    if request.form.get("qr_flow") == "1" and amenity_id is not None:
        return redirect(url_for("attendance.qr_checkin", amenity_id=amenity_id))
    return redirect("/")


@bp.route('/')
def home():
    logged_in_user = session.get('name')
    if not logged_in_user:
        return render_template("home.html")

    resident_id = session.get('resident_id')
    resident = services.get_profile_details(resident_id) if resident_id else None
    society_id = session.get("society_id")
    society_name = session.get("society_name")
    if resident:
        society_id = resident.get("society_id", society_id)
        society_name = resident.get("society_name") or society_name
        session["society_id"] = society_id
        session["society_name"] = society_name
    months = services.get_last_n_months(n=12)
    residents = []
    family_activity_insights = None
    family_members = []
    flat_search=""
    if society_id is not None:
        amenities = services.get_amenities(society_id=society_id)
        occupancy = services.get_current_occupancy(society_id=society_id)
    else:
        amenities = []
        occupancy = []
    logged_in_flat = session.get('flat')
    resident_mobile = None
    resident_type = None
    announcement = services.get_current_announcement()

    if resident_id:
        family_members = services.get_family_members(resident_id)

    household_member_names = []
    if logged_in_user:
        household_member_names.append(logged_in_user)
    household_member_names.extend(
        member["member_name"]
        for member in family_members
        if member.get("member_name")
    )

    for item in occupancy:
        item["active_member_names"] = []
        item["checked_in"] = False
        if resident_id:
            active_members = services.get_active_members(
                resident_id,
                item["purpose"],
                item["amenity_id"],
            )
            item["active_member_names"] = [
                member["name"] for member in active_members
            ]
            item["checked_in"] = bool(active_members)
        item["available_member_names"] = [
            member_name
            for member_name in household_member_names
            if member_name not in item["active_member_names"]
        ]

    if resident_id:
        family_activity_insights = services.get_family_activity_insights(resident_id)

    for item in occupancy:
        for member_name in item["active_member_names"]:
            if member_name not in household_member_names:
                household_member_names.append(member_name)

    if resident:
        resident_mobile = resident.get('mobile')
        resident_type = resident.get('resident_type')

    return render_template(
        'home.html',
        months=months,
        residents=residents,
        flat_search=flat_search,
        amenities=amenities,
        occupancy=occupancy,
        logged_in_user=logged_in_user,
        logged_in_flat=logged_in_flat,
        resident_type=resident_type,
        family_activity_insights=family_activity_insights,
        family_members=family_members,
        household_member_names=household_member_names,
        announcement=announcement,
        resident_mobile=resident_mobile,
        society_name=society_name,
    )

@bp.route('/profile/update', methods=['POST'])
def update_profile():
    resident_id = session.get('resident_id')
    mobile = request.form.get('mobile', '').strip()

    if not resident_id:
        return jsonify({"error": "Resident not logged in."}), 401

    if not re.fullmatch(r"[0-9]{7,15}", mobile):
        return jsonify({"error": "Enter a mobile number with 7 to 15 digits."}), 400

    family_member_names = request.form.getlist("family_member_name")
    family_member_relationships = request.form.getlist(
        "family_member_relationship"
    )
    if len(family_member_names) != len(family_member_relationships):
        return jsonify({"error": "Invalid family member data."}), 400

    try:
        remove_indexes = {
            int(value) for value in request.form.getlist("remove_member")
        }
    except ValueError:
        return jsonify({"error": "Invalid family member selection."}), 400

    if any(index < 0 or index >= len(family_member_names) for index in remove_indexes):
        return jsonify({"error": "Invalid family member selection."}), 400

    new_member_names = request.form.getlist("new_member_name")
    new_relationships = request.form.getlist("new_relationship")
    if len(new_member_names) != len(new_relationships):
        return jsonify({"error": "Invalid new family member data."}), 400

    members_to_add = []
    for member_name, relationship in zip(new_member_names, new_relationships):
        member_name = member_name.strip()
        relationship = relationship.strip()
        if not member_name and not relationship:
            continue
        if not member_name or not relationship:
            return jsonify({
                "error": "Enter both a name and relationship for each new family member."
            }), 400
        if len(member_name) > 100 or len(relationship) > 50:
            return jsonify({
                "error": "Family member names must be at most 100 characters and relationships at most 50."
            }), 400
        members_to_add.append((member_name, relationship))

    conn = database.get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE residents
            SET mobile = %s
            WHERE resident_id = %s
        """, (mobile, resident_id))

        for index in sorted(remove_indexes):
            cursor.execute("""
                UPDATE family_members
                SET active = FALSE
                WHERE resident_id = %s
                    AND member_name = %s
                    AND COALESCE(relationship, '') = %s
                    AND active = TRUE
                LIMIT 1
            """, (
                resident_id,
                family_member_names[index],
                family_member_relationships[index],
            ))

        for member_name, relationship in members_to_add:
            cursor.execute("""
                INSERT INTO family_members
                    (resident_id, member_name, relationship, active)
                VALUES (%s, %s, %s, TRUE)
            """, (resident_id, member_name, relationship))

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()

    return jsonify({
        "message": "Profile updated.",
        "mobile": mobile,
        "family_members": services.get_family_members(resident_id),
    })

@bp.route('/select-member', methods=['POST'])
def select_member():
    resident_id = session.get("resident_id")
    amenity_name = request.form.get("amenity_name")
    amenity_id = request.form.get("amenity_id")
    action = request.form.get("action")
    print("Action:", action)

    if action == "out":
        family_members = services.get_active_members(
            resident_id,
            amenity_name,
            amenity_id,
        )
    else:
        family_members = services.get_family_members(resident_id)

    print(family_members)


    return render_template(
        "select_member.html",
        family_members=family_members,
        amenity_name=amenity_name,
        amenity_id=amenity_id,
        action=action
    )

@bp.route('/family-checkin', methods=['POST'])
def family_checkin():
    selected_member = request.form.get("member")
    amenity_name = request.form.get("amenity_name")
    amenity_id_value = request.form.get("amenity_id", "").strip()
    resident_id = session.get("resident_id")
    action = request.form.get("action")

    if action not in ("in", "out"):
        flash("Select a valid check-in or check-out action.", "error")
        return _redirect_after_family_checkin()

    try:
        amenity_id = int(amenity_id_value) if amenity_id_value else None
    except ValueError:
        flash("Select a valid amenity.", "error")
        return _redirect_after_family_checkin()

    if not resident_id:
        if request.form.get("qr_flow") == "1" and amenity_id is not None:
            return redirect(url_for(
                "auth.login",
                next=url_for("attendance.qr_checkin", amenity_id=amenity_id),
            ))
        return redirect(url_for("auth.login"))

    resident = services.get_resident_details(resident_id)
    if resident is None:
        session.pop("resident_id", None)
        return redirect(url_for("auth.login"))
    society_id = resident.get("society_id", session.get("society_id"))
    if society_id is None:
        flash("Your account is not associated with a society.", "error")
        return _redirect_after_family_checkin(amenity_id)

    if amenity_id is not None:
        amenity = services.get_amenity_details(
            amenity_id,
            society_id=society_id,
        )
        if amenity is None:
            flash("This amenity is not available.", "error")
            return _redirect_after_family_checkin(amenity_id)
        amenity_name = amenity["amenity_name"]

    if action == "in":
        checkin_error = services.get_amenity_checkin_error(
            amenity_name,
            amenity_id,
            society_id=society_id,
        )
        if checkin_error:
            flash(checkin_error, "error")
            return _redirect_after_family_checkin(amenity_id)
        if amenity_id is None:
            amenity_id = services.get_active_amenity_id(
                amenity_name,
                society_id=society_id,
            )
        if amenity_id is None:
            flash("This amenity is not available.", "error")
            return _redirect_after_family_checkin()

    flat = resident["flat"]
    member_id = resident["resident_id"]
    if selected_member != "Me" and action == "in":
        family_names = {
            member["member_name"]
            for member in services.get_family_members(resident_id)
        }
        if selected_member not in family_names:
            flash("Select a valid household member.", "error")
            return _redirect_after_family_checkin(amenity_id)

    if selected_member == "Me":
        name = resident["name"]
    else:
        name = selected_member

    now = datetime.now()

    if action == "in":
        active_members = services.get_active_members(
            member_id,
            amenity_name,
            amenity_id,
        )
        if any(member["name"] == name for member in active_members):
            flash("That family member is already checked in to this amenity.", "error")
            return _redirect_after_family_checkin(amenity_id)
        row = [
            name,
            flat,
            member_id,
            amenity_name,
            now.date(),
            now.time(),
            amenity_id,
        ]
        services.write_to_sheet(row)
    elif action == "out":
        active_members = services.get_active_members(
            member_id,
            amenity_name,
            amenity_id,
        )
        if not any(member["name"] == name for member in active_members):
            flash(
                "That family member is not currently checked in to this amenity.",
                "error",
            )
            return _redirect_after_family_checkin(amenity_id)
        services.update_out_time(now.time(), member_id, amenity_name, name, amenity_id)

    return _redirect_after_family_checkin(amenity_id)

@bp.route('/profile')
def profile():
    resident_id = session.get('resident_id')

    resident = services.get_profile_details(resident_id)
    family_members = services.get_family_members(resident_id)

    return render_template(
        'profile.html',
        resident=resident,
        family_members=family_members
    )
