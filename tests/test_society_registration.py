import json
import unittest
from urllib.parse import parse_qs, urlsplit
from unittest.mock import MagicMock, Mock, patch

from app import app
from attendance_app import services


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
            {
                "society_id": 1,
                "society_name": "Ivy Apartments",
                "admin_whatsapp": "+91 98765-43210",
            },
        ]), patch("attendance_app.services.get_active_flats", return_value=["A-602"]), patch(
            "attendance_app.database.get_db_connection", return_value=connection
        ), patch(
            "attendance_app.services.send_resident_registration_notification"
        ) as notify_admin:
            response = self.client.post("/register", data={
                "name": "Tenant Resident",
                "society_id": "1",
                "flat": "A-602",
                "mobile": "9876543210",
                "password": "P@ssword1234",
                "resident_type": "Tenant",
                "owner_name": "Owner Resident",
                "owner_mobile": "1234567890",
            }, follow_redirects=True)

        insert_values = cursor.execute.call_args.args[1]
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Request received", response.data)
        self.assertIn(b"Your registration is with the community team for review.", response.data)
        self.assertEqual(insert_values[8:], ("Owner Resident", "1234567890"))
        connection.commit.assert_called_once()
        notify_admin.assert_called_once_with(
            "+91 98765-43210",
            "Tenant Resident",
            "A-602",
            "Ivy Apartments",
        )

    def test_registration_uses_the_selected_society_for_flat_and_admin_notification(self):
        cursor = Mock()
        connection = Mock()
        connection.cursor.return_value = cursor
        societies = [
            {
                "society_id": 1,
                "society_name": "Ivy Apartments",
                "admin_whatsapp": "+91 11111-11111",
            },
            {
                "society_id": 2,
                "society_name": "Ivy Nia",
                "admin_whatsapp": "+91 22222-22222",
            },
        ]

        with patch(
            "attendance_app.services.get_active_societies",
            return_value=societies,
        ), patch(
            "attendance_app.services.get_active_flats",
            return_value=["N-101"],
        ) as get_flats, patch(
            "attendance_app.database.get_db_connection",
            return_value=connection,
        ), patch(
            "attendance_app.services.send_resident_registration_notification",
        ) as notify_admin:
            response = self.client.post("/register", data={
                "name": "Ivy Nia Resident",
                "society_id": "2",
                "flat": "N-101",
                "mobile": "9876543210",
                "password": "P@ssword1234",
                "resident_type": "Owner",
            }, follow_redirects=True)

        self.assertEqual(response.status_code, 200)
        get_flats.assert_called_once_with(2)
        self.assertEqual(cursor.execute.call_args.args[1][7], 2)
        notify_admin.assert_called_once_with(
            "+91 22222-22222",
            "Ivy Nia Resident",
            "N-101",
            "Ivy Nia",
        )

    def test_registration_succeeds_and_warns_when_notification_fails(self):
        cursor = Mock()
        connection = Mock()
        connection.cursor.return_value = cursor
        with patch("attendance_app.services.get_active_societies", return_value=[
            {
                "society_id": 1,
                "society_name": "Ivy Apartments",
                "admin_whatsapp": "919876543210",
            },
        ]), patch("attendance_app.services.get_active_flats", return_value=["A-602"]), patch(
            "attendance_app.database.get_db_connection", return_value=connection
        ), patch(
            "attendance_app.services.send_resident_registration_notification",
            side_effect=RuntimeError("provider unavailable"),
        ):
            response = self.client.post("/register", data={
                "name": "Owner Resident",
                "society_id": "1",
                "flat": "A-602",
                "mobile": "9876543210",
                "password": "P@ssword1234",
                "resident_type": "Owner",
            }, follow_redirects=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"registration was saved", response.data)
        self.assertIn(b"couldn&#39;t notify the society administrator", response.data)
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

    def test_society_request_opens_prefilled_whatsapp_message(self):
        with patch.dict("os.environ", {
            "SUPER_ADMIN_WHATSAPP": "+91 98765-43210",
        }), patch("attendance_app.services.get_active_societies", return_value=[]):
            response = self.client.post("/request-society", data={
                "society_name": "New Gardens",
                "city": "Pune",
                "requester_name": "Pooja Pootula",
            })

        self.assertEqual(response.status_code, 302)
        destination = urlsplit(response.location)
        self.assertEqual(destination.scheme, "https")
        self.assertEqual(destination.netloc, "wa.me")
        self.assertEqual(destination.path, "/919876543210")
        message = parse_qs(destination.query)["text"][0]
        self.assertIn("Society: New Gardens", message)
        self.assertIn("City: Pune", message)
        self.assertIn("Requested by: Pooja Pootula", message)

    def test_society_request_reports_missing_whatsapp_configuration(self):
        with patch.dict("os.environ", {"SUPER_ADMIN_WHATSAPP": ""}), patch(
            "attendance_app.services.get_active_societies", return_value=[]
        ):
            response = self.client.post("/request-society", data={
                "society_name": "New Gardens",
                "city": "Pune",
                "requester_name": "Pooja Pootula",
            })

        self.assertEqual(response.status_code, 503)
        self.assertIn(b"WhatsApp requests are not configured", response.data)

    def test_registration_notification_uses_meta_cloud_api_template(self):
        response = MagicMock()
        response.__enter__.return_value = response
        with patch.dict("os.environ", {
            "WHATSAPP_ACCESS_TOKEN": "test-token",
            "WHATSAPP_PHONE_NUMBER_ID": "123456",
            "WHATSAPP_GRAPH_API_VERSION": "v99.0",
            "WHATSAPP_TEMPLATE_NAME": "resident_registration_pending",
            "WHATSAPP_TEMPLATE_LANGUAGE": "en_US",
        }), patch("attendance_app.societies.urlopen", return_value=response) as urlopen:
            services.send_resident_registration_notification(
                "+91 98765-43210",
                "Resident One",
                "A-602",
                "Ivy Apartments",
            )

        request = urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, (
            "https://graph.facebook.com/v99.0/123456/messages"
        ))
        self.assertEqual(request.get_header("Authorization"), "Bearer test-token")
        self.assertEqual(payload["to"], "919876543210")
        self.assertEqual(payload["template"]["name"], "resident_registration_pending")
        self.assertEqual(
            [parameter["text"] for parameter in
             payload["template"]["components"][0]["parameters"]],
            ["Resident One", "A-602", "Ivy Apartments"],
        )
        response.read.assert_called_once()

    def test_super_admin_can_save_a_society_whatsapp_contact(self):
        with self.client.session_transaction() as session:
            session["is_admin"] = True
            session["is_super_admin"] = True

        cursor = Mock()
        cursor.rowcount = 1
        connection = Mock()
        connection.cursor.return_value = cursor
        with patch("attendance_app.database.get_db_connection", return_value=connection):
            response = self.client.post(
                "/admin/societies/1/whatsapp",
                data={"admin_whatsapp": "+91 98765-43210"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            cursor.execute.call_args.args[1],
            ("919876543210", 1),
        )
        connection.commit.assert_called_once()

    def test_flats_endpoint_returns_only_active_flats_for_the_society(self):
        cursor = Mock()
        cursor.fetchall.return_value = [{"flat_number": "A-602"}]
        connection = Mock()
        connection.cursor.return_value = cursor

        with patch("attendance_app.database.get_db_connection", return_value=connection):
            response = self.client.get("/societies/2/flats")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, ["A-602"])
        self.assertIn("f.is_active = TRUE", cursor.execute.call_args.args[0])
        self.assertEqual(cursor.execute.call_args.args[1], (2,))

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
