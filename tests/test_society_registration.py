import unittest
from unittest.mock import MagicMock, Mock, patch

from app import SUPER_ADMIN_EMAIL, app, send_society_request


class SocietyRegistrationTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        app.config["SECRET_KEY"] = "test-secret"
        self.client = app.test_client()

    def test_registration_uses_society_and_flat_dropdowns(self):
        societies = [{
            "society_id": 1,
            "society_name": "Ivy Apartments",
            "city": "Pune",
        }]
        with patch("attendance_app.services.get_active_societies", return_value=societies):
            response = self.client.get("/register")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Select your society", response.data)
        self.assertIn(b"Ivy Apartments", response.data)
        self.assertIn(b'name="flat"', response.data)
        self.assertNotIn(b'type="text" name="flat"', response.data)
        self.assertIn(b'id="tenant-owner-details"', response.data)
        self.assertIn(b'name="owner_name"', response.data)
        self.assertIn(b'name="owner_mobile"', response.data)

    def test_tenant_registration_requires_owner_contact_details(self):
        with patch("attendance_app.services.get_active_societies", return_value=[
            {"society_id": 1, "society_name": "Ivy Apartments"},
        ]), patch("attendance_app.services.get_active_flats", return_value=["A-602"]), patch(
            "attendance_app.database.get_db_connection"
        ) as get_db_connection:
            response = self.client.post("/register", data={
                "name": "Tenant Resident",
                "society_id": "1",
                "flat": "A-602",
                "mobile": "9876543210",
                "password": "P@ssword1234",
                "resident_type": "Tenant",
                "owner_name": "",
                "owner_mobile": "",
            })

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Enter the owner&#39;s name", response.data)
        self.assertIn(b"Enter the owner&#39;s mobile number", response.data)
        get_db_connection.assert_not_called()

    def test_tenant_registration_saves_owner_contact_details(self):
        cursor = Mock()
        connection = Mock()
        connection.cursor.return_value = cursor

        with patch("attendance_app.services.get_active_societies", return_value=[
            {"society_id": 1, "society_name": "Ivy Apartments"},
        ]), patch("attendance_app.services.get_active_flats", return_value=["A-602"]), patch(
            "attendance_app.database.get_db_connection", return_value=connection
        ):
            response = self.client.post("/register", data={
                "name": "Tenant Resident",
                "society_id": "1",
                "flat": "A-602",
                "mobile": "9876543210",
                "password": "P@ssword1234",
                "resident_type": "Tenant",
                "owner_name": "Owner Resident",
                "owner_mobile": "1234567890",
            })

        insert_values = cursor.execute.call_args.args[1]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(insert_values[8:], ("Owner Resident", "1234567890"))
        connection.commit.assert_called_once()

    def test_registration_rejects_flat_not_listed_for_the_selected_society(self):
        with patch("attendance_app.services.get_active_societies", return_value=[
            {"society_id": 1, "society_name": "Ivy Apartments"},
        ]), patch("attendance_app.services.get_active_flats", return_value=["A-602"]), patch(
            "attendance_app.database.get_db_connection"
        ) as get_db_connection:
            response = self.client.post("/register", data={
                "name": "Pooja Pootula",
                "society_id": "1",
                "flat": "A-999",
                "mobile": "9876543210",
                "password": "P@ssword1234",
                "resident_type": "Owner",
            })

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Choose a flat from the list", response.data)
        get_db_connection.assert_not_called()

    def test_society_request_is_sent_to_the_super_admin(self):
        with patch("attendance_app.services.send_society_request") as send_request, patch(
            "attendance_app.services.get_active_societies", return_value=[]
        ):
            response = self.client.post("/request-society", data={
                "society_name": "New Gardens",
                "city": "Pune",
                "requester_name": "Pooja Pootula",
                "requester_email": "pooja@example.com",
            })

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"emailed to the super admin", response.data)
        send_request.assert_called_once_with(
            "New Gardens",
            "Pune",
            "Pooja Pootula",
            "pooja@example.com",
        )

    def test_society_request_email_uses_configured_smtp_and_recipient(self):
        smtp = MagicMock()
        smtp_context = MagicMock()
        smtp_context.__enter__.return_value = smtp
        with patch.dict("os.environ", {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": "587",
            "SMTP_USERNAME": "mailer@example.com",
            "SMTP_PASSWORD": "test-password",
            "SMTP_FROM_EMAIL": "mailer@example.com",
            "SMTP_USE_TLS": "true",
        }), patch("app.smtplib.SMTP", return_value=smtp_context) as smtp_factory:
            send_society_request(
                "New Gardens",
                "Pune",
                "Pooja Pootula",
                "pooja@example.com",
            )

        smtp_factory.assert_called_once_with(
            "smtp.example.com",
            587,
            timeout=10,
        )
        smtp.starttls.assert_called_once()
        smtp.login.assert_called_once_with("mailer@example.com", "test-password")
        message = smtp.send_message.call_args.args[0]
        self.assertEqual(message["To"], SUPER_ADMIN_EMAIL)
        self.assertEqual(message["Reply-To"], "pooja@example.com")

    def test_flats_endpoint_returns_only_active_flats_for_the_society(self):
        cursor = Mock()
        cursor.fetchall.return_value = [{"flat_number": "A-602"}]
        connection = Mock()
        connection.cursor.return_value = cursor

        with patch("attendance_app.database.get_db_connection", return_value=connection):
            response = self.client.get("/societies/1/flats")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, ["A-602"])
        self.assertIn("f.is_active = TRUE", cursor.execute.call_args.args[0])

    def test_regular_admin_cannot_manage_flats(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True

        with patch("attendance_app.database.get_db_connection") as get_db_connection:
            response = self.client.post(
                "/admin/societies/1/flats",
                data={"flat_number": "A-602"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/")
        get_db_connection.assert_not_called()

    def test_super_admin_can_add_a_flat_to_a_society(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True
            session["is_super_admin"] = True

        cursor = Mock()
        cursor.fetchone.side_effect = [(1,), None]
        connection = Mock()
        connection.cursor.return_value = cursor
        with patch("attendance_app.database.get_db_connection", return_value=connection):
            response = self.client.post(
                "/admin/societies/1/flats",
                data={"flat_number": "A-602"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.endswith("#societies-section"))
        self.assertEqual(
            cursor.execute.call_args.args[1],
            (1, "A-602"),
        )
        connection.commit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
