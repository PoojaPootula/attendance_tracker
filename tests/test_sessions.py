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
            "society_id": 12,
            "society_name": "Maple Court",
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
                self.assertEqual(current_session["society_id"], 12)
                self.assertEqual(current_session["society_name"], "Maple Court")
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

    def test_first_visit_shows_only_brand_and_account_actions(self):
        with self.app.test_client() as client:
            with patch("attendance_app.services.get_profile_details") as get_profile:
                response = client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'class="landing-brand">avenly</h1>', response.data)
        self.assertIn(b">Register</a>", response.data)
        self.assertIn(b">Login</a>", response.data)
        self.assertNotIn(b"Ivy Apartments", response.data)
        self.assertNotIn(b"Swimming Pool", response.data)
        get_profile.assert_not_called()

    def test_signed_in_home_uses_the_resident_society_and_amenities(self):
        with self.app.test_client() as client:
            with client.session_transaction() as current_session:
                current_session.update({
                    "resident_id": "RESIDENT1",
                    "name": "Resident One",
                    "society_id": 12,
                    "society_name": "Maple Court",
                })

            resident = {
                "society_id": 12,
                "society_name": "Maple Court",
                "mobile": "9876543210",
                "resident_type": "Owner",
            }
            with patch(
                "attendance_app.services.get_profile_details",
                return_value=resident,
            ), patch("attendance_app.services.get_amenities", return_value=[]) as amenities, patch(
                "attendance_app.services.get_current_occupancy", return_value=[]
            ) as occupancy, patch(
                "attendance_app.services.get_current_announcement", return_value=None
            ), patch("attendance_app.services.get_family_members", return_value=[]), patch(
                "attendance_app.services.get_family_activity_insights", return_value={}
            ):
                response = client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Maple Court", response.data)
        amenities.assert_called_once_with(society_id=12)
        occupancy.assert_called_once_with(society_id=12)


if __name__ == "__main__":
    unittest.main()
