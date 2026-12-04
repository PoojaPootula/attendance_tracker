import unittest
from unittest.mock import patch

from app import app


EMPTY_ATTENDANCE_DASHBOARD = {
    "amenities": [],
    "selected_amenity": "Gym",
    "amenity_error": None,
    "summary": {
        "today_checkins": 0,
        "last_7_days_checkins": 0,
        "last_30_days_checkins": 0,
    },
    "underutilized_amenities": [],
    "recent_activity": [],
    "most_active_residents": [],
    "currently_inside": [],
    "period": "last_30_days",
    "start_date": "",
    "end_date": "",
}


class AnnouncementRouteTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        app.config["SECRET_KEY"] = "test-secret"
        self.client = app.test_client()

    def sign_in_as_admin(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True
            session["resident_id"] = "ADMIN1"

    def test_admin_can_publish_and_replace_the_current_notice(self):
        self.sign_in_as_admin()

        with patch("attendance_app.services.save_announcement") as save_announcement:
            response = self.client.post(
                "/admin/announcements",
                data={
                    "title": "  Pool maintenance  ",
                    "message": "  Pool closes Sunday.  ",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith("/admin#announcements-section"))
        save_announcement.assert_called_once_with(
            "Pool maintenance",
            "Pool closes Sunday.",
            "ADMIN1",
        )

    def test_admin_can_clear_the_current_notice(self):
        self.sign_in_as_admin()

        with patch("attendance_app.services.clear_announcement") as clear_announcement:
            response = self.client.post("/admin/announcements/clear")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith("/admin#announcements-section"))
        clear_announcement.assert_called_once_with()

    def test_blank_announcement_message_is_rejected(self):
        self.sign_in_as_admin()

        with patch("attendance_app.services.get_pending_residents", return_value=[]), patch(
            "attendance_app.services.get_admin_analytics",
            return_value={
                "todays_checkins": 0,
                "most_popular_amenity": None,
                "active_residents": 0,
            },
        ), patch("attendance_app.services.get_current_announcement", return_value=None), patch(
            "attendance_app.services.save_announcement"
        ) as save_announcement, patch(
            "attendance_app.services.get_attendance_dashboard",
            return_value=EMPTY_ATTENDANCE_DASHBOARD,
        ), patch(
            "attendance_app.services.get_current_occupancy",
            return_value=[],
        ):
            response = self.client.post(
                "/admin/announcements",
                data={"title": "Notice", "message": "   "},
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Enter an announcement message.", response.data)
        save_announcement.assert_not_called()

    def test_blank_announcement_title_is_rejected(self):
        self.sign_in_as_admin()

        with patch("attendance_app.services.get_pending_residents", return_value=[]), patch(
            "attendance_app.services.get_admin_analytics",
            return_value={
                "todays_checkins": 0,
                "most_popular_amenity": None,
                "active_residents": 0,
            },
        ), patch("attendance_app.services.get_current_announcement", return_value=None), patch(
            "attendance_app.services.save_announcement"
        ) as save_announcement, patch(
            "attendance_app.services.get_attendance_dashboard",
            return_value=EMPTY_ATTENDANCE_DASHBOARD,
        ), patch(
            "attendance_app.services.get_current_occupancy",
            return_value=[],
        ):
            response = self.client.post(
                "/admin/announcements",
                data={"title": "   ", "message": "Pool closes Sunday."},
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Enter an announcement title.", response.data)
        save_announcement.assert_not_called()

    def test_announcement_title_and_message_limits_are_enforced(self):
        self.sign_in_as_admin()

        with patch("attendance_app.services.get_pending_residents", return_value=[]), patch(
            "attendance_app.services.get_admin_analytics",
            return_value={
                "todays_checkins": 0,
                "most_popular_amenity": None,
                "active_residents": 0,
            },
        ), patch("attendance_app.services.get_current_announcement", return_value=None), patch(
            "attendance_app.services.save_announcement"
        ) as save_announcement, patch(
            "attendance_app.services.get_attendance_dashboard",
            return_value=EMPTY_ATTENDANCE_DASHBOARD,
        ), patch(
            "attendance_app.services.get_current_occupancy",
            return_value=[],
        ):
            title_response = self.client.post(
                "/admin/announcements",
                data={"title": "T" * 201, "message": "Valid message"},
            )
            message_response = self.client.post(
                "/admin/announcements",
                data={"title": "Valid title", "message": "M" * 501},
            )

        self.assertEqual(title_response.status_code, 400)
        self.assertIn(b"title must be 200 characters or fewer", title_response.data)
        self.assertEqual(message_response.status_code, 400)
        self.assertIn(b"message must be 500 characters or fewer", message_response.data)
        save_announcement.assert_not_called()

    def test_resident_home_shows_current_announcement(self):
        title = "Pool Maintenance"
        message = "Swimming Pool closed Sunday."
        with self.client.session_transaction() as session:
            session["resident_id"] = "RESIDENT1"
            session["name"] = "Resident One"
            session["society_id"] = 1

        with patch("attendance_app.services.get_amenities", return_value=[]), patch(
            "attendance_app.services.get_current_occupancy",
            return_value=[],
        ), patch("attendance_app.services.get_profile_details", return_value=None), patch(
            "attendance_app.services.get_current_announcement",
            return_value={"title": title, "message": message},
        ):
            response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(title.encode(), response.data)
        self.assertIn(message.encode(), response.data)
        self.assertIn(b"announcement-track", response.data)


if __name__ == "__main__":
    unittest.main()
