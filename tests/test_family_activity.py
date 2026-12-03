import unittest
from datetime import time
from unittest.mock import Mock, patch

from app import app, get_family_activity_insights, update_out_time


class FamilyActivityTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        app.config["SECRET_KEY"] = "test-secret"
        self.client = app.test_client()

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

        with patch("app.get_db_connection", return_value=connection):
            insights = get_family_activity_insights("RESIDENT1")

        summary_query = cursor.execute.call_args_list[0]
        self.assertIn("GROUP BY name, purpose", summary_query.args[0])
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

        with patch("app.get_db_connection", return_value=connection):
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

    def test_home_displays_insights_instead_of_the_attendance_log(self):
        with self.client.session_transaction() as session:
            session["resident_id"] = "RESIDENT1"
            session["name"] = "Resident One"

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
        with patch("app.get_amenities", return_value=[]), patch(
            "app.get_current_occupancy", return_value=[]
        ), patch("app.get_current_announcement", return_value=None), patch(
            "app.get_family_activity_insights", return_value=insights
        ), patch("app.get_family_members", return_value=[]):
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
