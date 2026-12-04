import unittest
from unittest.mock import Mock, patch

from app import app


class ProfileUpdateTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        app.config["SECRET_KEY"] = "test-secret"
        self.client = app.test_client()

    def sign_in(self):
        with self.client.session_transaction() as session:
            session["resident_id"] = "RESIDENT1"
            session["name"] = "Resident One"

    def test_profile_update_saves_mobile_adds_and_removes_family_members(self):
        self.sign_in()
        connection = Mock()
        cursor = connection.cursor.return_value
        updated_family = [
            {"member_name": "New Member", "relationship": "Sibling", "active": True}
        ]

        with patch("attendance_app.database.get_db_connection", return_value=connection), patch(
            "attendance_app.services.get_family_members", return_value=updated_family
        ) as get_family_members:
            response = self.client.post(
                "/profile/update",
                data={
                    "mobile": "1234567890",
                    "family_member_name": ["Existing Member"],
                    "family_member_relationship": ["Child"],
                    "remove_member": ["0"],
                    "new_member_name": ["New Member"],
                    "new_relationship": ["Sibling"],
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["mobile"], "1234567890")
        self.assertEqual(response.json["family_members"], updated_family)
        self.assertEqual(cursor.execute.call_count, 3)
        self.assertIn("UPDATE residents", cursor.execute.call_args_list[0].args[0])
        self.assertIn("UPDATE family_members", cursor.execute.call_args_list[1].args[0])
        self.assertIn("resident_id = %s", cursor.execute.call_args_list[1].args[0])
        self.assertIn("INSERT INTO family_members", cursor.execute.call_args_list[2].args[0])
        connection.commit.assert_called_once()
        get_family_members.assert_called_once_with("RESIDENT1")

    def test_invalid_mobile_does_not_open_database_connection(self):
        self.sign_in()

        with patch("attendance_app.database.get_db_connection") as get_db_connection:
            response = self.client.post(
                "/profile/update",
                data={"mobile": "not-a-phone-number"},
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("7 to 15 digits", response.json["error"])
        get_db_connection.assert_not_called()

    def test_profile_update_requires_a_logged_in_resident(self):
        response = self.client.post(
            "/profile/update",
            data={"mobile": "1234567890"},
        )

        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
