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


bp = Blueprint("auth", __name__)

@bp.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == "GET":
        return render_template("login.html")

    mobile = request.form.get("mobile")
    password = request.form.get("password")

    user = services.authenticate_user(mobile, password)

    if user:
        session.clear()
        session.permanent = True
        session['resident_id'] = user['resident_id']
        session['name'] = user['name']
        session['flat'] = user['flat']
        session["society_id"] = user.get("society_id")
        session["society_name"] = user.get("society_name")
        session["is_super_admin"] = bool(user.get("is_super_admin", False))
        session["is_admin"] = bool(
            user.get("is_admin", False) or session["is_super_admin"]
        )

        next_url = request.args.get("next", "")
        if next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        return redirect('/')

    return "Invalid Credentials!", 401

@bp.route('/logout')
def logout():

    session.clear()

    return redirect('/')
