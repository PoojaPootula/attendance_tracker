import unittest
from datetime import datetime
from unittest.mock import ANY, Mock, patch

from app import (
    app,
    approve_resident,
    get_attendance_dashboard,
    get_pending_residents,
    reject_resident,
)


class AdminResidentsRouteTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        app.config["SECRET_KEY"] = "test-secret"
        self.client = app.test_client()

    def test_admin_can_get_an_svg_qr_for_the_public_amenity_checkin_url(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True

        qr = Mock()
        qr.make_image.return_value.save.side_effect = lambda output: output.write(
            b"<svg xmlns='http://www.w3.org/2000/svg'></svg>"
        )
        previous_base_url = app.config.get("PUBLIC_BASE_URL", "")
        app.config["PUBLIC_BASE_URL"] = "https://avenly.example"
        try:
            with patch(
                "attendance_app.services.get_amenity_details",
                return_value={"amenity_id": 3, "amenity_name": "Gym"},
            ), patch(
                "attendance_app.routes.admin.qrcode.QRCode",
                return_value=qr,
            ) as qr_factory:
                response = self.client.get("/admin/amenities/3/qr.svg")
        finally:
            app.config["PUBLIC_BASE_URL"] = previous_base_url

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/svg+xml")
        self.assertIn(b"<svg", response.data)
        qr_factory.assert_called_once()
        qr.add_data.assert_called_once_with(
            "https://avenly.example/checkin/3"
        )

    def test_attendance_dashboard_queries_filtered_activity_and_open_checkins(self):
        cursor = Mock()
        cursor.fetchall.side_effect = [
            [
                {"amenity_id": 1, "amenity_name": "Gym"},
                {"amenity_id": 2, "amenity_name": "Swimming Pool"},
            ],
            [{"amenity_name": "Gym", "checkins": 2}],
            [{
                "id": 13,
                "name": "Pooja",
                "flat": "A1",
                "purpose": "Gym",
                "minutes_open": 90,
            }],
            [{"name": "Pooja", "flat": "A1", "checkins": 2}],
            [{"name": "Pooja", "flat": "A1", "purpose": "Gym"}],
        ]
        cursor.fetchone.return_value = {
            "today_checkins": 1,
            "last_7_days_checkins": 3,
            "last_30_days_checkins": 7,
        }
        connection = Mock()
        connection.cursor.return_value = cursor

        with patch("attendance_app.database.get_db_connection", return_value=connection):
            dashboard = get_attendance_dashboard(
                "custom",
                "2026-12-01",
                "2026-12-03",
                "Gym",
            )

        underutilized_call = cursor.execute.call_args_list[2]
        activity_call = cursor.execute.call_args_list[3]
        inside_call = cursor.execute.call_args_list[5]
        self.assertIn("BETWEEN %s AND %s", underutilized_call.args[0])
        self.assertEqual(underutilized_call.args[1], ("2026-12-01", "2026-12-03"))
        self.assertEqual(
            activity_call.args[1],
            ("2026-12-01", "2026-12-03", 1, "Gym"),
        )
        self.assertIn("a.amenity_id = am.amenity_id", underutilized_call.args[0])
        self.assertIn("out_time IS NULL", inside_call.args[0])
        self.assertIn("minutes_open", inside_call.args[0])
        self.assertEqual(dashboard["summary"]["last_7_days_checkins"], 3)
        self.assertEqual(dashboard["selected_amenity"], "Gym")

    def test_admin_residents_routes_render_pending_residents(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True
            session["is_super_admin"] = True

        pending = [{
            "resident_id": "RESIDENT1",
            "name": "Resident One",
            "flat": "A1",
            "mobile": "9876543210",
            "resident_type": "Owner",
            "requested_at": datetime(2026, 12, 4, 10, 30),
            "status": "pending",
        }]
        analytics = {
            "todays_checkins": 4,
            "most_popular_amenity": "Gym",
            "active_residents": 7,
        }
        attendance_dashboard = {
            "amenities": [
                {"amenity_name": "GYM"},
                {"amenity_name": "Swimming Pool"},
                {"amenity_name": "Table Tennies"},
            ],
            "selected_amenity": "GYM",
            "amenity_error": None,
            "summary": {
                "today_checkins": 4,
                "last_7_days_checkins": 12,
                "last_30_days_checkins": 127,
            },
            "underutilized_amenities": [
                {"amenity_name": "Swimming Pool", "checkins": 0},
            ],
            "recent_activity": [
                {
                    "name": "Resident One",
                    "flat": "A1",
                    "purpose": "GYM",
                    "date": "2026-12-03",
                    "in_time": "09:00:00",
                    "out_time": None,
                },
            ],
            "most_active_residents": [
                {"name": "Resident One", "flat": "A1", "checkins": 4},
            ],
            "currently_inside": [
                {
                    "id": 12,
                    "name": "Resident One",
                    "flat": "A1",
                    "purpose": "GYM",
                    "date": "2026-12-03",
                    "in_time": "09:00:00",
                    "minutes_open": 60,
                },
            ],
            "period": "last_30_days",
            "start_date": "",
            "end_date": "",
        }
        amenity_settings = [{
            "amenity_id": 1,
            "purpose": "Gym",
            "max_capacity": 12,
            "maintenance_mode": False,
            "count": 4,
        }]
        society_management = [{
            "society_id": 1,
            "society_name": "Ivy Apartments",
            "city": "Pune",
            "flats": ["A-602"],
        }]
        with patch("attendance_app.services.get_pending_residents", return_value=pending), patch(
            "attendance_app.services.get_admin_analytics",
            return_value=analytics,
        ), patch("attendance_app.services.get_current_announcement", return_value=None), patch(
            "attendance_app.services.get_attendance_dashboard",
            return_value=attendance_dashboard,
        ), patch(
            "attendance_app.services.get_current_occupancy",
            return_value=amenity_settings,
        ), patch(
            "attendance_app.services.get_society_management_data",
            return_value=society_management,
        ):
            admin_page = self.client.get("/admin")
            self.assertEqual(admin_page.status_code, 200)
            admin_brand_position = admin_page.data.index(b'class="admin-brand"')
            admin_home_position = admin_page.data.index(b'class="admin-home-link"')
            self.assertLess(admin_brand_position, admin_home_position)
            self.assertIn(b'href="#residents-section"', admin_page.data)
            self.assertIn(b'href="#attendance-section"', admin_page.data)
            self.assertIn(b"Resident One", admin_page.data)
            self.assertIn(b"Requested At", admin_page.data)
            self.assertIn(b"2026-12-04 10:30", admin_page.data)
            self.assertIn(b"Reject", admin_page.data)
            self.assertIn(b"/reject-resident/RESIDENT1", admin_page.data)
            self.assertIn(b"Today's Check-ins", admin_page.data)
            self.assertIn(b">4<", admin_page.data)
            self.assertIn(b"Gym", admin_page.data)
            self.assertIn(b">7<", admin_page.data)
            self.assertIn(b"Last 30 Days", admin_page.data)
            self.assertIn(b"Open check-ins", admin_page.data)
            self.assertIn(b"Mark checked out", admin_page.data)
            self.assertIn(b"Pool", admin_page.data)
            self.assertIn(b"TT", admin_page.data)
            self.assertIn(b"Resident One", admin_page.data)
            self.assertIn(b"Swimming Pool", admin_page.data)
            self.assertIn(b"Amenity Status", admin_page.data)
            self.assertIn(b"Capacity Management", admin_page.data)
            self.assertIn(b"Maintenance Mode", admin_page.data)
            self.assertIn(b"Current Occupancy Snapshot", admin_page.data)
            self.assertIn(b'/admin/amenities/1/qr.svg', admin_page.data)
            self.assertIn(b"Open QR for printing", admin_page.data)
            self.assertIn(b"Societies &amp; Flats", admin_page.data)
            self.assertIn(b"A-602", admin_page.data)

            for path in ("/admin/residents", "/pending-residents"):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b"Resident One", response.data)

    def test_admin_attendance_dashboard_accepts_custom_dates_and_amenity(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True

        attendance_dashboard = {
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
            "period": "custom",
            "start_date": "2026-12-01",
            "end_date": "2026-12-03",
        }
        with patch("attendance_app.services.get_pending_residents", return_value=[]), patch(
            "attendance_app.services.get_admin_analytics", return_value={}
        ), patch("attendance_app.services.get_current_announcement", return_value=None), patch(
            "attendance_app.services.get_attendance_dashboard",
            return_value=attendance_dashboard,
        ) as get_attendance_dashboard, patch(
            "attendance_app.services.get_current_occupancy",
            return_value=[],
        ):
            response = self.client.get(
                "/admin?period=custom&start_date=2026-12-01"
                "&end_date=2026-12-03&amenity=Gym"
            )

        self.assertEqual(response.status_code, 200)
        get_attendance_dashboard.assert_called_once_with(
            "custom",
            "2026-12-01",
            "2026-12-03",
            "Gym",
        )
        self.assertIn(b'value="custom" selected', response.data)
        self.assertIn(b"2026-12-01", response.data)

    def test_admin_can_manually_close_an_open_attendance_record(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True

        with patch("attendance_app.services.close_open_attendance_by_id", return_value=True) as close:
            response = self.client.post("/admin/attendance/42/checkout")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith("/admin#attendance-section"))
        close.assert_called_once_with(42, ANY)

    def test_admin_gets_error_when_open_checkin_was_already_closed(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True

        with patch("attendance_app.services.close_open_attendance_by_id", return_value=False):
            response = self.client.post("/admin/attendance/42/checkout")

        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            self.assertEqual(
                session["_flashes"][0][1],
                "That check-in is already closed or could not be found.",
            )

    def test_non_admin_cannot_manually_close_an_open_attendance_record(self):
        with patch("attendance_app.services.close_open_attendance_by_id") as close:
            response = self.client.post("/admin/attendance/42/checkout")

        self.assertEqual(response.status_code, 302)
        close.assert_not_called()

    def test_approval_returns_to_the_inline_admin_section(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True
            session["society_id"] = 1

        with patch("attendance_app.services.approve_resident", return_value=True) as approve:
            response = self.client.post("/approve-resident/RESIDENT1")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith("/admin#residents-section"))
        approve.assert_called_once_with("RESIDENT1", 1)

    def test_resident_approval_is_restricted_to_the_admins_society(self):
        cursor = Mock()
        cursor.rowcount = 1
        connection = Mock()
        connection.cursor.return_value = cursor

        with patch("attendance_app.database.get_db_connection", return_value=connection):
            approved = approve_resident("RESIDENT1", society_id=2)

        self.assertTrue(approved)
        self.assertIn("society_id = %s", cursor.execute.call_args.args[0])
        self.assertEqual(cursor.execute.call_args.args[1], ("RESIDENT1", 2, 2))

    def test_pending_resident_query_is_restricted_to_a_society(self):
        cursor = Mock()
        cursor.fetchall.return_value = []
        connection = Mock()
        connection.cursor.return_value = cursor

        with patch("attendance_app.database.get_db_connection", return_value=connection):
            self.assertEqual(get_pending_residents(society_id=2), [])

        self.assertIn("r.society_id = %s", cursor.execute.call_args.args[0])
        self.assertEqual(cursor.execute.call_args.args[1], (2, 2))

    def test_society_admin_only_sees_its_pending_residents(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True
            session["society_id"] = 2

        with patch(
            "attendance_app.services.get_pending_residents",
            return_value=[],
        ) as get_pending:
            response = self.client.get("/admin/residents")

        self.assertEqual(response.status_code, 200)
        get_pending.assert_called_once_with(2)

    def test_reject_marks_only_pending_residents_as_rejected(self):
        cursor = Mock()
        cursor.rowcount = 1
        connection = Mock()
        connection.cursor.return_value = cursor

        with patch("attendance_app.database.get_db_connection", return_value=connection):
            rejected = reject_resident("RESIDENT1", society_id=2)

        self.assertTrue(rejected)
        cursor.execute.assert_called_once()
        self.assertIn("status = 'rejected'", cursor.execute.call_args.args[0])
        self.assertIn("status = 'pending'", cursor.execute.call_args.args[0])
        self.assertIn("society_id = %s", cursor.execute.call_args.args[0])
        self.assertEqual(cursor.execute.call_args.args[1], ("RESIDENT1", 2, 2))
        connection.commit.assert_called_once()

    def test_rejection_returns_to_inline_residents_section(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True
            session["society_id"] = 1

        with patch("attendance_app.services.reject_resident", return_value=True) as reject:
            response = self.client.post("/reject-resident/RESIDENT1")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith("/admin#residents-section"))
        reject.assert_called_once_with("RESIDENT1", 1)

    def test_non_admin_cannot_view_or_approve_residents(self):
        with patch("attendance_app.services.get_pending_residents") as get_pending_residents:
            response = self.client.get("/admin/residents")
        self.assertEqual(response.status_code, 302)
        get_pending_residents.assert_not_called()

        with patch("attendance_app.services.approve_resident") as approve_resident:
            response = self.client.post("/approve-resident/RESIDENT1")
        self.assertEqual(response.status_code, 302)
        approve_resident.assert_not_called()

        with patch("attendance_app.services.reject_resident") as reject_resident:
            response = self.client.post("/reject-resident/RESIDENT1")
        self.assertEqual(response.status_code, 302)
        reject_resident.assert_not_called()


if __name__ == "__main__":
    unittest.main()
