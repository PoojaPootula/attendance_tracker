import unittest
from datetime import time
from unittest.mock import Mock, patch

from app import (
    app,
    close_open_attendance_by_id,
    get_family_activity_insights,
    update_out_time,
    write_to_sheet,
)


class FamilyActivityTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        app.config["SECRET_KEY"] = "test-secret"
        self.client = app.test_client()

    def test_qr_page_shows_checkin_and_checkout_members_for_the_scanned_amenity(self):
        with self.client.session_transaction() as session:
            session["resident_id"] = "RESIDENT1"

        with patch(
            "attendance_app.services.get_amenity_details",
            return_value={"amenity_id": 7, "amenity_name": "Gym"},
        ), patch(
            "attendance_app.services.get_resident_details",
            return_value={"name": "Resident One", "society_id": 1},
        ), patch(
            "attendance_app.services.get_family_members",
            return_value=[{"member_name": "Child"}],
        ), patch(
            "attendance_app.services.get_active_members",
            return_value=[{"name": "Resident One"}],
        ), patch(
            "attendance_app.services.get_amenity_checkin_error",
            return_value=None,
        ):
            response = self.client.get("/checkin/7")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Who is using this amenity?", response.data)
        self.assertIn(b'value="Child"', response.data)
        self.assertIn(b'value="Me"', response.data)
        self.assertIn(b'name="amenity_id" value="7"', response.data)
        self.assertIn(b"Check in", response.data)
        self.assertIn(b"Check out", response.data)

    def test_qr_checkin_uses_existing_family_checkin_validation_and_returns_to_qr(self):
        with self.client.session_transaction() as session:
            session["resident_id"] = "RESIDENT1"

        resident = {
            "resident_id": "RESIDENT1",
            "name": "Resident One",
            "flat": "A1",
            "society_id": 1,
        }
        with patch(
            "attendance_app.services.get_amenity_details",
            return_value={"amenity_id": 7, "amenity_name": "Gym"},
        ), patch(
            "attendance_app.services.get_amenity_checkin_error",
            return_value=None,
        ), patch(
            "attendance_app.services.get_resident_details",
            return_value=resident,
        ), patch(
            "attendance_app.services.get_family_members",
            return_value=[{"member_name": "Child"}],
        ), patch(
            "attendance_app.services.get_active_members",
            return_value=[],
        ), patch("attendance_app.services.write_to_sheet") as write:
            response = self.client.post(
                "/family-checkin",
                data={
                    "member": "Child",
                    "amenity_name": "Gym",
                    "amenity_id": "7",
                    "action": "in",
                    "qr_flow": "1",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/checkin/7")
        self.assertEqual(write.call_args.args[0][0:4], [
            "Child", "A1", "RESIDENT1", "Gym",
        ])
        self.assertEqual(write.call_args.args[0][6], 7)

    def test_qr_page_requires_login_and_login_returns_to_local_qr_path(self):
        response = self.client.get("/checkin/7")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/login?next=/checkin/7")

        user = {
            "resident_id": "RESIDENT1",
            "name": "Resident One",
            "flat": "A1",
            "society_id": 1,
            "is_admin": False,
            "is_super_admin": False,
        }
        with patch("attendance_app.services.authenticate_user", return_value=user):
            login_response = self.client.post(
                response.location,
                data={"mobile": "1234567890", "password": "password"},
            )

        self.assertEqual(login_response.status_code, 302)
        self.assertEqual(login_response.location, "/checkin/7")

    def test_login_does_not_redirect_to_an_external_next_url(self):
        user = {
            "resident_id": "RESIDENT1",
            "name": "Resident One",
            "flat": "A1",
            "society_id": 1,
            "is_admin": False,
            "is_super_admin": False,
        }
        with patch("attendance_app.services.authenticate_user", return_value=user):
            response = self.client.post(
                "/login?next=https://example.com",
                data={"mobile": "1234567890", "password": "password"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/")

    def test_insights_aggregate_recent_usage_by_member_and_amenity(self):
        cursor = Mock()
        cursor.fetchall.return_value = [
            {
                "name": "Harikrishna",
                "purpose": "Gym",
                "visits_30_days": 3,
                "visits_this_week": 2,
                "minutes_this_week": 75,
            },
            {
                "name": "Sanyukth",
                "purpose": "Table Tennis",
                "visits_30_days": 4,
                "visits_this_week": 1,
                "minutes_this_week": 30,
            },
            {
                "name": "Sanyukth",
                "purpose": "Swimming Pool",
                "visits_30_days": 2,
                "visits_this_week": 1,
                "minutes_this_week": 15,
            },
        ]
        cursor.fetchone.return_value = {
            "name": "Sanyukth",
            "purpose": "Swimming Pool",
            "date": "2026-12-03",
            "in_time": "13:39:27",
            "out_time": "14:28:21",
        }
        connection = Mock()
        connection.cursor.return_value = cursor

        with patch("attendance_app.database.get_db_connection", return_value=connection):
            insights = get_family_activity_insights("RESIDENT1")

        summary_query = cursor.execute.call_args_list[0]
        self.assertIn(
            "GROUP BY a.name, COALESCE(am.amenity_name, a.purpose)",
            summary_query.args[0],
        )
        self.assertIn("INTERVAL 29 DAY", summary_query.args[0])
        self.assertEqual(summary_query.args[1], ("RESIDENT1",))
        self.assertEqual(insights["visits_this_week"], 4)
        self.assertEqual(insights["minutes_this_week"], 120)
        self.assertEqual(insights["popular_amenity"], {
            "name": "Table Tennis",
            "visits": 4,
        })
        self.assertEqual(insights["most_active_member"], {
            "name": "Sanyukth",
            "visits": 6,
        })
        self.assertEqual(insights["latest_visit"]["purpose"], "Swimming Pool")

    def test_checkout_updates_only_the_selected_family_member(self):
        cursor = Mock()
        cursor.rowcount = 1
        connection = Mock()
        connection.cursor.return_value = cursor

        with patch("attendance_app.database.get_db_connection", return_value=connection):
            update_out_time(
                time(11, 30),
                "RESIDENT1",
                "Swimming Pool",
                "Family Member",
            )

        query = cursor.execute.call_args
        self.assertIn("name = %s", query.args[0])
        self.assertEqual(
            query.args[1],
            (time(11, 30), "RESIDENT1", "Swimming Pool", "Family Member"),
        )
        connection.commit.assert_called_once()

    def test_checkout_targets_attendance_by_stable_amenity_id(self):
        cursor = Mock()
        cursor.rowcount = 1
        connection = Mock()
        connection.cursor.return_value = cursor

        with patch("attendance_app.database.get_db_connection", return_value=connection):
            update_out_time(
                time(11, 30),
                "RESIDENT1",
                "Renamed Gym",
                "Family Member",
                amenity_id=7,
            )

        query = cursor.execute.call_args
        self.assertIn("amenity_id = %s", query.args[0])
        self.assertIn("amenity_id IS NULL", query.args[0])
        self.assertEqual(
            query.args[1],
            (time(11, 30), "RESIDENT1", "Family Member", 7, "Renamed Gym"),
        )

    def test_attendance_insert_persists_amenity_id(self):
        cursor = Mock()
        connection = Mock()
        connection.cursor.return_value = cursor
        row = [
            "Resident One",
            "A1",
            "RESIDENT1",
            "Gym",
            "2026-12-03",
            time(9, 0),
            7,
        ]

        with patch("attendance_app.database.get_db_connection", return_value=connection):
            write_to_sheet(row)

        self.assertIn("amenity_id", cursor.execute.call_args.args[0])
        self.assertEqual(cursor.execute.call_args.args[1], row)
        connection.commit.assert_called_once()

    def test_family_checkin_uses_the_selected_amenity_id(self):
        with self.client.session_transaction() as session:
            session["resident_id"] = "RESIDENT1"

        resident = {
            "resident_id": "RESIDENT1",
            "name": "Resident One",
            "flat": "A1",
            "society_id": 1,
        }
        amenity = {"amenity_id": 7, "amenity_name": "Gym"}
        with patch("attendance_app.services.get_amenity_details", return_value=amenity), patch(
            "attendance_app.services.get_amenity_checkin_error", return_value=None
        ), patch("attendance_app.services.get_resident_details", return_value=resident), patch(
            "attendance_app.services.get_active_members", return_value=[]
        ), patch(
            "attendance_app.services.write_to_sheet"
        ) as write:
            response = self.client.post(
                "/family-checkin",
                data={
                    "member": "Me",
                    "amenity_name": "Old Gym Name",
                    "amenity_id": "7",
                    "action": "in",
                },
            )

        self.assertEqual(response.status_code, 302)
        row = write.call_args.args[0]
        self.assertEqual(row[3], "Gym")
        self.assertEqual(row[6], 7)

    def test_checkout_rejects_a_member_not_checked_in_to_that_amenity(self):
        with self.client.session_transaction() as session:
            session["resident_id"] = "RESIDENT1"

        resident = {
            "resident_id": "RESIDENT1",
            "name": "Resident One",
            "flat": "A1",
            "society_id": 1,
        }
        with patch(
            "attendance_app.services.get_amenity_details",
            return_value={"amenity_id": 7, "amenity_name": "Carroms"},
        ), patch("attendance_app.services.get_resident_details", return_value=resident), patch(
            "attendance_app.services.get_active_members", return_value=[{"name": "Child"}]
        ) as get_active_members, patch("attendance_app.services.update_out_time") as update_out_time:
            response = self.client.post(
                "/family-checkin",
                data={
                    "member": "Me",
                    "amenity_name": "Carroms",
                    "amenity_id": "7",
                    "action": "out",
                },
            )

        self.assertEqual(response.status_code, 302)
        get_active_members.assert_called_once_with(
            "RESIDENT1",
            "Carroms",
            7,
        )
        update_out_time.assert_not_called()

    def test_home_passes_each_amenitys_active_family_members_to_the_modal(self):
        with self.client.session_transaction() as session:
            session["resident_id"] = "RESIDENT1"
            session["name"] = "Resident One"
            session["society_id"] = 1

        occupancy = [{
            "amenity_id": 7,
            "purpose": "Carroms",
            "max_capacity": 12,
            "maintenance_mode": False,
            "count": 1,
        }]
        family_members = [
            {"member_name": "Child One", "relationship": "Son"},
            {"member_name": "Child Two", "relationship": "Son"},
        ]
        with patch("attendance_app.services.get_amenities", return_value=[]), patch(
            "attendance_app.services.get_current_occupancy", return_value=occupancy
        ), patch(
            "attendance_app.services.get_active_members",
            return_value=[{"name": "Child One"}],
        ) as get_active_members, patch(
            "attendance_app.services.get_current_announcement", return_value=None
        ), patch("attendance_app.services.get_family_activity_insights", return_value={}), patch(
            "attendance_app.services.get_family_members", return_value=family_members
        ), patch("attendance_app.services.get_profile_details", return_value=None):
            response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        get_active_members.assert_called_once_with("RESIDENT1", "Carroms", 7)
        self.assertIn(b'data-members="[&#34;Resident One&#34;, &#34;Child Two&#34;]"', response.data)
        self.assertIn(b'data-members="[&#34;Child One&#34;]"', response.data)

    def test_admin_close_updates_only_the_selected_open_attendance_row(self):
        cursor = Mock()
        cursor.rowcount = 1
        connection = Mock()
        connection.cursor.return_value = cursor

        with patch("attendance_app.database.get_db_connection", return_value=connection):
            closed = close_open_attendance_by_id(42, time(11, 30))

        self.assertTrue(closed)
        self.assertIn("id = %s AND out_time IS NULL", cursor.execute.call_args.args[0])
        self.assertEqual(cursor.execute.call_args.args[1], (time(11, 30), 42))
        connection.commit.assert_called_once()

    def test_home_displays_insights_instead_of_the_attendance_log(self):
        with self.client.session_transaction() as session:
            session["resident_id"] = "RESIDENT1"
            session["name"] = "Resident One"
            session["society_id"] = 1

        insights = {
            "visits_30_days": 9,
            "visits_this_week": 4,
            "minutes_this_week": 120,
            "popular_amenity": {"name": "Table Tennis", "visits": 4},
            "most_active_member": {"name": "Sanyukth", "visits": 6},
            "latest_visit": {
                "name": "Sanyukth",
                "purpose": "Swimming Pool",
                "date": "2026-12-03",
                "in_time": "13:39:27",
                "out_time": "14:28:21",
            },
        }
        with patch("attendance_app.services.get_amenities", return_value=[]), patch(
            "attendance_app.services.get_current_occupancy", return_value=[]
        ), patch("attendance_app.services.get_profile_details", return_value=None), patch(
            "attendance_app.services.get_current_announcement", return_value=None
        ), patch(
            "attendance_app.services.get_family_activity_insights", return_value=insights
        ), patch("attendance_app.services.get_family_members", return_value=[]):
            response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        brand_position = response.data.index(b'class="nav-brand"')
        home_link_position = response.data.index(b'href="/">Home</a>')
        self.assertLess(brand_position, home_link_position)
        self.assertIn(b"Visits", response.data)
        self.assertIn(b"Table Tennis", response.data)
        self.assertIn(b"Sanyukth", response.data)
        self.assertIn(b"Latest visit", response.data)
        self.assertNotIn(b"Time spent:", response.data)


if __name__ == "__main__":
    unittest.main()
