import unittest
from unittest.mock import patch

from app import app


class AdminResidentsRouteTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        app.config["SECRET_KEY"] = "test-secret"
        self.client = app.test_client()

    def test_admin_residents_routes_render_pending_residents(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True

        pending = [{
            "resident_id": "RESIDENT1",
            "name": "Resident One",
            "flat": "A1",
            "mobile": "9876543210",
            "resident_type": "Owner",
            "status": "pending",
        }]
        analytics = {
            "todays_checkins": 4,
            "most_popular_amenity": "Gym",
            "active_residents": 7,
        }
        with patch("app.get_pending_residents", return_value=pending), patch(
            "app.get_admin_analytics",
            return_value=analytics,
        ), patch("app.get_current_announcement", return_value=None):
            admin_page = self.client.get("/admin")
            self.assertEqual(admin_page.status_code, 200)
            self.assertIn(b'href="#residents-section"', admin_page.data)
            self.assertIn(b"Resident One", admin_page.data)
            self.assertIn(b"Today's Check-ins", admin_page.data)
            self.assertIn(b">4<", admin_page.data)
            self.assertIn(b"Gym", admin_page.data)
            self.assertIn(b">7<", admin_page.data)

            for path in ("/admin/residents", "/pending-residents"):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b"Resident One", response.data)

    def test_approval_returns_to_the_inline_admin_section(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True

        with patch("app.approve_resident") as approve_resident:
            response = self.client.post("/approve-resident/RESIDENT1")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith("/admin#residents-section"))
        approve_resident.assert_called_once_with("RESIDENT1")

    def test_non_admin_cannot_view_or_approve_residents(self):
        with patch("app.get_pending_residents") as get_pending_residents:
            response = self.client.get("/admin/residents")
        self.assertEqual(response.status_code, 302)
        get_pending_residents.assert_not_called()

        with patch("app.approve_resident") as approve_resident:
            response = self.client.post("/approve-resident/RESIDENT1")
        self.assertEqual(response.status_code, 302)
        approve_resident.assert_not_called()


if __name__ == "__main__":
    unittest.main()
