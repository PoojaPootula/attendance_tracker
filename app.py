import os
import smtplib

from attendance_app import create_app
from attendance_app.services import *  # noqa: F401,F403

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
