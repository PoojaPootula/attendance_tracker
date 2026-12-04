import unittest
from unittest.mock import Mock, patch

from app import (
    app,
    get_amenities,
    get_amenity_checkin_error,
    get_amenity_emoji,
    maintenance_mode_enabled,
)


class AmenityManagementTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        app.config["SECRET_KEY"] = "test-secret"
        self.client = app.test_client()

    def sign_in_as_admin(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True

    def test_amenity_emoji_matches_name_and_has_a_fallback(self):
        self.assertEqual(get_amenity_emoji("Table Tennis"), "🏓")
        self.assertEqual(get_amenity_emoji("Swimming Pool"), "🏊")
        self.assertEqual(get_amenity_emoji("Yoga Studio"), "🧘")
        self.assertEqual(get_amenity_emoji("Unknown Amenity"), "🏢")

    def test_resident_amenity_list_excludes_disabled_amenities(self):
        cursor = Mock()
        connection = Mock()
        connection.cursor.return_value = cursor
        cursor.fetchall.return_value = []

        with patch("attendance_app.database.get_db_connection", return_value=connection):
            self.assertEqual(get_amenities(), [])

        self.assertIn("WHERE is_active = TRUE", cursor.execute.call_args.args[0])

    def test_amenity_list_is_filtered_to_a_society(self):
        cursor = Mock()
        connection = Mock()
        connection.cursor.return_value = cursor
        cursor.fetchall.return_value = []

        with patch("attendance_app.database.get_db_connection", return_value=connection):
            self.assertEqual(get_amenities(society_id=12), [])

        self.assertIn("society_id = %s", cursor.execute.call_args.args[0])
        self.assertEqual(cursor.execute.call_args.args[1], (12, 12))

    def test_admin_can_add_an_amenity(self):
        self.sign_in_as_admin()
        with self.client.session_transaction() as session:
            session["society_id"] = 12

        with patch("attendance_app.services.add_amenity", return_value=True) as add_amenity:
            response = self.client.post(
                "/admin/amenities",
                data={"amenity_name": "Yoga Studio", "max_capacity": "18"},
            )

        self.assertEqual(response.status_code, 302)
        add_amenity.assert_called_once_with("Yoga Studio", 18, 12)

    def test_super_admin_assigns_new_amenity_to_an_active_society(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True
            session["is_super_admin"] = True

        with patch(
            "attendance_app.services.get_active_societies",
            return_value=[{"society_id": 12}],
        ), patch("attendance_app.services.add_amenity", return_value=True) as add_amenity:
            response = self.client.post(
                "/admin/amenities",
                data={
                    "amenity_name": "Yoga Studio",
                    "max_capacity": "18",
                    "society_id": "12",
                },
            )

        self.assertEqual(response.status_code, 302)
        add_amenity.assert_called_once_with("Yoga Studio", 18, 12)

    def test_non_admin_cannot_add_an_amenity(self):
        with patch("attendance_app.services.add_amenity") as add_amenity:
            response = self.client.post(
                "/admin/amenities",
                data={"amenity_name": "Yoga Studio"},
            )

        self.assertEqual(response.status_code, 302)
        add_amenity.assert_not_called()

    def test_admin_can_disable_an_unoccupied_amenity(self):
        self.sign_in_as_admin()

        with patch(
            "attendance_app.services.get_amenity_details",
            return_value={"amenity_id": 8, "is_active": True},
        ), patch(
            "attendance_app.services.get_current_occupancy",
            return_value=[{"amenity_id": 8, "count": 0}],
        ), patch("attendance_app.services.set_amenity_active") as set_active:
            response = self.client.post(
                "/admin/amenities/8/status",
                data={"is_active": "false"},
            )

        self.assertEqual(response.status_code, 302)
        set_active.assert_called_once_with(8, False)

    def test_admin_can_enable_a_disabled_amenity(self):
        self.sign_in_as_admin()

        with patch(
            "attendance_app.services.get_amenity_details",
            return_value={"amenity_id": 8, "is_active": False},
        ), patch("attendance_app.services.get_current_occupancy") as get_occupancy, patch(
            "attendance_app.services.set_amenity_active"
        ) as set_active:
            response = self.client.post(
                "/admin/amenities/8/status",
                data={"is_active": "true"},
            )

        self.assertEqual(response.status_code, 302)
        get_occupancy.assert_not_called()
        set_active.assert_called_once_with(8, True)

    def test_admin_cannot_disable_an_occupied_amenity(self):
        self.sign_in_as_admin()

        with patch(
            "attendance_app.services.get_amenity_details",
            return_value={"amenity_id": 8, "is_active": True},
        ), patch(
            "attendance_app.services.get_current_occupancy",
            return_value=[{"amenity_id": 8, "count": 1}],
        ), patch("attendance_app.services.set_amenity_active") as set_active:
            response = self.client.post(
                "/admin/amenities/8/status",
                data={"is_active": "false"},
            )

        self.assertEqual(response.status_code, 302)
        set_active.assert_not_called()
        with self.client.session_transaction() as session:
            self.assertIn("cannot be disabled", session["_flashes"][0][1])

    def test_admin_can_save_capacity_and_maintenance_mode(self):
        self.sign_in_as_admin()

        with patch("attendance_app.services.get_amenity_details", return_value={"amenity_id": 2}), patch(
            "attendance_app.services.update_amenity_settings"
        ) as update_settings:
            response = self.client.post(
                "/admin/amenities/2",
                data={"max_capacity": "24", "maintenance_mode": "on"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith("/admin#amenities-section"))
        update_settings.assert_called_once_with(2, 24, True)

    def test_unchecked_maintenance_checkbox_saves_false(self):
        self.sign_in_as_admin()

        with patch(
            "attendance_app.services.get_amenity_details",
            return_value={"amenity_id": 2, "max_capacity": 24},
        ), patch("attendance_app.services.update_amenity_settings") as update_settings:
            response = self.client.post(
                "/admin/amenities/2",
                data={"max_capacity": "24"},
            )

        self.assertEqual(response.status_code, 302)
        update_settings.assert_called_once_with(2, 24, False)

    def test_invalid_capacity_does_not_update_amenity(self):
        self.sign_in_as_admin()

        with patch("attendance_app.services.get_amenity_details", return_value={"amenity_id": 2}), patch(
            "attendance_app.services.update_amenity_settings"
        ) as update_settings:
            response = self.client.post(
                "/admin/amenities/2",
                data={"max_capacity": "0"},
            )

        self.assertEqual(response.status_code, 302)
        update_settings.assert_not_called()
        with self.client.session_transaction() as session:
            self.assertIn("Capacity must be between 1", session["_flashes"][0][1])

    def test_non_admin_cannot_change_amenity_settings(self):
        with patch("attendance_app.services.get_amenity_details") as get_amenity_details, patch(
            "attendance_app.services.update_amenity_settings"
        ) as update_settings:
            response = self.client.post(
                "/admin/amenities/2",
                data={"max_capacity": "24"},
            )

        self.assertEqual(response.status_code, 302)
        get_amenity_details.assert_not_called()
        update_settings.assert_not_called()

    def test_checkin_is_disabled_during_maintenance(self):
        with self.client.session_transaction() as session:
            session["resident_id"] = "RESIDENT1"

        with patch(
            "attendance_app.services.get_amenity_checkin_error",
            return_value="This amenity is under maintenance. Check-in is disabled.",
        ), patch("attendance_app.services.write_to_sheet") as write_to_sheet:
            response = self.client.post(
                "/family-checkin",
                data={
                    "member": "Me",
                    "amenity_name": "Swimming Pool",
                    "action": "in",
                },
            )

        self.assertEqual(response.status_code, 302)
        write_to_sheet.assert_not_called()

    def test_quick_checkin_and_legacy_checkin_cannot_bypass_maintenance(self):
        resident = {
            "resident_id": "RESIDENT1",
            "name": "Resident One",
            "flat": "A1",
            "society_id": 1,
        }
        amenity = {"amenity_id": 4, "amenity_name": "Swimming Pool"}
        with patch("attendance_app.services.get_resident_details", return_value=resident), patch(
            "attendance_app.services.get_amenities", return_value=[]
        ), patch("attendance_app.services.get_amenity_details", return_value=amenity), patch(
            "attendance_app.services.get_amenity_checkin_error",
            return_value="This amenity is under maintenance. Check-in is disabled.",
        ), patch("attendance_app.services.write_to_sheet") as write_to_sheet:
            quick_response = self.client.post(
                "/quick-checkin",
                data={"amenity_name": "Swimming Pool", "action": "in"},
            )
            legacy_response = self.client.post(
                "/attendance",
                data={
                    "resident_id": "RESIDENT1",
                    "amenity_id": "4",
                    "action": "in",
                },
            )

        self.assertEqual(quick_response.status_code, 302)
        self.assertEqual(legacy_response.status_code, 302)
        write_to_sheet.assert_not_called()

    def test_checkout_remains_available_during_maintenance(self):
        with self.client.session_transaction() as session:
            session["resident_id"] = "RESIDENT1"

        resident = {
            "resident_id": "RESIDENT1",
            "name": "Resident One",
            "flat": "A1",
            "society_id": 1,
        }
        with patch("attendance_app.services.get_resident_details", return_value=resident), patch(
            "attendance_app.services.get_amenity_checkin_error"
        ) as checkin_error, patch(
            "attendance_app.services.get_active_members",
            return_value=[{"name": "Resident One"}],
        ), patch("attendance_app.services.update_out_time") as update_out_time:
            response = self.client.post(
                "/family-checkin",
                data={
                    "member": "Me",
                    "amenity_name": "Swimming Pool",
                    "action": "out",
                },
            )

        self.assertEqual(response.status_code, 302)
        checkin_error.assert_not_called()
        update_out_time.assert_called_once()

    def test_maintenance_and_capacity_errors_are_reported(self):
        with patch(
            "attendance_app.amenities.get_current_occupancy",
            return_value=[{
                "purpose": "Swimming Pool",
                "maintenance_mode": True,
                "max_capacity": 24,
                "count": 3,
            }],
        ):
            error = get_amenity_checkin_error("Swimming Pool")

        self.assertEqual(
            error,
            "This amenity is under maintenance. Check-in is disabled.",
        )

        with patch(
            "attendance_app.amenities.get_current_occupancy",
            return_value=[{
                "purpose": "Swimming Pool",
                "maintenance_mode": False,
                "max_capacity": 3,
                "count": 3,
            }],
        ):
            error = get_amenity_checkin_error("Swimming Pool")

        self.assertEqual(
            error,
            "This amenity is at capacity. Please wait for someone to check out.",
        )

        with patch(
            "attendance_app.amenities.get_current_occupancy",
            return_value=[{
                "purpose": "Swimming Pool",
                "maintenance_mode": False,
                "max_capacity": None,
                "count": 0,
            }],
        ):
            error = get_amenity_checkin_error("Swimming Pool")

        self.assertIn("Capacity is not configured", error)

    def test_legacy_text_maintenance_values_are_normalized(self):
        self.assertFalse(maintenance_mode_enabled("0"))
        self.assertFalse(maintenance_mode_enabled("false"))
        self.assertFalse(maintenance_mode_enabled(None))
        self.assertTrue(maintenance_mode_enabled("1"))
        self.assertTrue(maintenance_mode_enabled("Under"))

    def test_resident_dashboard_disables_pool_checkin_during_maintenance(self):
        with self.client.session_transaction() as session:
            session["resident_id"] = "RESIDENT1"
            session["name"] = "Resident One"
            session["society_id"] = 1

        occupancy = [{
            "amenity_id": 4,
            "purpose": "Swimming Pool",
            "max_capacity": 24,
            "maintenance_mode": True,
            "count": 3,
            "checked_in": False,
        }]
        with patch("attendance_app.services.get_amenities", return_value=[]), patch(
            "attendance_app.services.get_current_occupancy",
            return_value=occupancy,
        ), patch("attendance_app.services.get_profile_details", return_value={
            "resident_id": "RESIDENT1",
            "society_id": 1,
            "society_name": "Ivy Apartments",
            "mobile": "9876543210",
            "resident_type": "Owner",
        }), patch("attendance_app.services.get_current_announcement", return_value=None), patch(
            "attendance_app.services.get_family_activity_insights", return_value={}
        ), patch("attendance_app.services.get_family_members", return_value=[]), patch(
            "attendance_app.services.get_active_members", return_value=[]
        ):
            response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Under Maintenance - Check In Disabled", response.data)
        self.assertIn(b"disabled", response.data)


if __name__ == "__main__":
    unittest.main()
