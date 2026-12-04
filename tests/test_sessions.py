import unittest
from datetime import timedelta
from unittest.mock import patch

from attendance_app import create_app


class LoginSessionTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True, SECRET_KEY="test-secret")

    @patch("attendance_app.services.authenticate_user")
    def test_login_sets_a_permanent_thirty_day_session(self, authenticate_user):
        authenticate_user.return_value = {
            "resident_id": "RESIDENT1",
            "name": "Resident One",
            "flat": "A1",
            "is_admin": False,
            "is_super_admin": False,
        }

        with self.app.test_client() as client:
            with client.session_transaction() as current_session:
                current_session["stale_value"] = True

            response = client.post(
                "/login",
                data={"mobile": "9876543210", "password": "password"},
            )

            with client.session_transaction() as current_session:
                self.assertTrue(current_session.permanent)
                self.assertEqual(current_session["resident_id"], "RESIDENT1")
                self.assertNotIn("stale_value", current_session)
                self.assertFalse(current_session["is_super_admin"])

        self.assertEqual(
            self.app.config["PERMANENT_SESSION_LIFETIME"],
            timedelta(days=30),
        )
        self.assertIn("Expires=", response.headers["Set-Cookie"])
        self.assertIn("SameSite=Lax", response.headers["Set-Cookie"])

    @patch("attendance_app.services.authenticate_user")
    def test_logout_clears_a_permanent_session(self, authenticate_user):
        authenticate_user.return_value = {
            "resident_id": "RESIDENT1",
            "name": "Resident One",
            "flat": "A1",
            "is_admin": False,
            "is_super_admin": False,
        }

        with self.app.test_client() as client:
            client.post(
                "/login",
                data={"mobile": "9876543210", "password": "password"},
            )
            response = client.get("/logout")

            with client.session_transaction() as current_session:
                self.assertEqual(dict(current_session), {})

        self.assertEqual(response.status_code, 302)


if __name__ == "__main__":
    unittest.main()
