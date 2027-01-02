from unittest.mock import patch

from django.test import TestCase


class HealthEndpointTests(TestCase):
    def test_health_endpoint_reports_database_ready(self):
        response = self.client.get("/api/health/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(response.json()["service"], "zim-edu-api")
        self.assertEqual(response.json()["dependencies"]["database"], "ok")

    @patch("core.views.connection.ensure_connection", side_effect=Exception("private database detail"))
    def test_health_endpoint_hides_database_failure_details(self, _ensure_connection):
        response = self.client.get("/api/health/")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {
            "status": "unavailable",
            "service": "zim-edu-api",
        })
        self.assertNotIn("private database detail", response.content.decode())

    @patch("core.views.connection.ensure_connection")
    def test_liveness_endpoint_does_not_depend_on_database(self, ensure_connection):
        response = self.client.get("/api/health/live/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "status": "ok",
            "service": "zim-edu-api",
        })
        ensure_connection.assert_not_called()

    def test_liveness_endpoint_rejects_non_get_methods(self):
        response = self.client.post("/api/health/live/")

        self.assertEqual(response.status_code, 405)
