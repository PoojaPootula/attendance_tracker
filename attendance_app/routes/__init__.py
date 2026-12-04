from .admin import bp as admin_blueprint
from .attendance import bp as attendance_blueprint
from .auth import bp as auth_blueprint
from .registration import bp as registration_blueprint
from .resident import bp as resident_blueprint


def register_blueprints(app):
    app.register_blueprint(auth_blueprint)
    app.register_blueprint(registration_blueprint)
    app.register_blueprint(resident_blueprint)
    app.register_blueprint(attendance_blueprint)
    app.register_blueprint(admin_blueprint)
