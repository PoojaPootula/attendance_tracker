import unittest
from unittest.mock import Mock, patch

from werkzeug.security import check_password_hash, generate_password_hash

from app import app, authenticate_user, password_strength_error, verify_password


class PasswordValidationTests(unittest.TestCase):
    def test_password_strength_policy(self):
        self.assertIsNone(password_strength_error("P@ssword1234"))
        self.assertIsNotNone(password_strength_error("Password123"))
        self.assertIsNotNone(password_strength_error("ABCDEFGHIJK1"))
        self.assertIsNotNone(password_strength_error("A" * 129))

    def test_password_verification_supports_hashes_and_legacy_passwords(self):
        password = "P@ssword1234"
        password_hash = generate_password_hash(password)

        self.assertTrue(verify_password(password_hash, password))
        self.assertFalse(verify_password(password_hash, "incorrect"))
        self.assertTrue(verify_password("legacy-password", "legacy-password"))
        self.assertFalse(verify_password("legacy-password", "incorrect"))

    def test_registration_rejects_weak_password_before_database_write(self):
        app.config["TESTING"] = True
        with app.test_client() as client:
            with patch("attendance_app.services.get_active_societies", return_value=[
                {"society_id": 1, "society_name": "Ivy Apartments"},
            ]), patch("attendance_app.services.get_active_flats", return_value=["A12/234"]), patch(
                "attendance_app.database.get_db_connection"
            ) as get_db_connection:
                response = client.post("/register", data={
                    "name": "Pooja Pootula",
                    "flat": "A12/234",
                    "society_id": "1",
                    "mobile": "9876543210",
                    "password": "Password123",
                    "resident_type": "Owner",
                })

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Use at least 12 characters", response.data)
        get_db_connection.assert_not_called()

    def test_registration_stores_a_password_hash(self):
        app.config["TESTING"] = True
        cursor = Mock()
        connection = Mock()
        connection.cursor.return_value = cursor
        password = "P@ssword1234"

        with app.test_client() as client:
            with patch("attendance_app.services.get_active_societies", return_value=[
                {"society_id": 2, "society_name": "Ivy Apartments"},
            ]), patch("attendance_app.services.get_active_flats", return_value=["A12/234"]), patch(
                "attendance_app.database.get_db_connection", return_value=connection
            ):
                response = client.post("/register", data={
                    "name": "Pooja Pootula",
                    "flat": "A12/234",
                    "society_id": "2",
                    "mobile": "9876543210",
                    "password": password,
                    "resident_type": "Owner",
                })

        stored_password = cursor.execute.call_args.args[1][4]
        selected_society_id = cursor.execute.call_args.args[1][7]
        owner_contact = cursor.execute.call_args.args[1][8:10]
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(stored_password, password)
        self.assertTrue(check_password_hash(stored_password, password))
        self.assertEqual(selected_society_id, 2)
        self.assertEqual(owner_contact, (None, None))
        self.assertLessEqual(len(stored_password), 255)
        connection.commit.assert_called_once()

    def test_legacy_password_is_rehashed_after_successful_login(self):
        lookup_cursor = Mock()
        lookup_cursor.fetchall.return_value = [{
            "resident_id": "RESIDENT1",
            "name": "Resident",
            "flat": "A1",
            "password": "legacy-password",
        }]
        lookup_connection = Mock()
        lookup_connection.cursor.return_value = lookup_cursor

        update_cursor = Mock()
        update_connection = Mock()
        update_connection.cursor.return_value = update_cursor

        with patch(
            "attendance_app.database.get_db_connection",
            side_effect=[lookup_connection, update_connection],
        ):
            user = authenticate_user("9876543210", "legacy-password")

        updated_hash = update_cursor.execute.call_args.args[1][0]
        self.assertEqual(user["resident_id"], "RESIDENT1")
        self.assertTrue(check_password_hash(updated_hash, "legacy-password"))
        update_connection.commit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
