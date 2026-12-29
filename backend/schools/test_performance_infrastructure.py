from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from schools.tasks import send_subscription_notifications


class PerformanceInfrastructureTests(SimpleTestCase):
    @override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}})
    def test_local_cache_backend_is_available(self):
        from django.core.cache import cache

        self.assertTrue(cache.set("zimedu-test-key", "ok", timeout=5))
        self.assertEqual(cache.get("zimedu-test-key"), "ok")

    @patch("schools.tasks.call_command")
    def test_subscription_notification_task_delegates_to_idempotent_command(self, call_command):
        result = send_subscription_notifications.run()

        call_command.assert_called_once_with("send_subscription_notifications")
        self.assertEqual(result, {"status": "completed"})
