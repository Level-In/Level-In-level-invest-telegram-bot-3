import contextlib
import io
import unittest
from unittest.mock import Mock, patch

import requests

import send_message as bot


def response(status, payload):
    result = Mock(spec=requests.Response)
    result.status_code = status
    result.ok = status < 400
    result.json.return_value = payload
    return result


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock(spec=requests.Session)
        self.output = io.StringIO()
        redirect = contextlib.redirect_stdout(self.output)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)

    def test_confirmed_requires_and_logs_message_id(self):
        self.session.post.return_value = response(200, {
            "ok": True, "result": {"message_id": 321},
        })

        self.assertIs(bot.send_message(self.session, "chat", 2), bot.Delivery.CONFIRMED)
        self.assertIn("message_id=321", self.output.getvalue())

    def test_transport_error_is_unknown_without_retry_or_leaking_details(self):
        self.session.post.side_effect = requests.ConnectionError("private URL")
        self.assertIs(bot.send_message(self.session, "chat", 2), bot.Delivery.UNKNOWN)
        self.session.post.assert_called_once()
        self.assertFalse(self.session.post.call_args.kwargs["allow_redirects"])
        self.assertNotIn("private URL", self.output.getvalue())

    def test_explicit_telegram_rejection_is_distinct(self):
        self.session.post.return_value = response(400, {"ok": False})
        self.assertIs(bot.send_message(self.session, "chat", 2), bot.Delivery.REJECTED)
        self.session.post.assert_called_once()

    def test_incomplete_success_and_server_errors_are_unknown(self):
        for status, payload in (
            (200, {"ok": True, "result": {"message_id": True}}),
            (503, {"ok": False}),
            (307, None),
        ):
            with self.subTest(status=status):
                self.session.post.return_value = response(status, payload)
                self.assertIs(bot.send_message(self.session, "chat", 2), bot.Delivery.UNKNOWN)

    def test_invalid_json_is_unknown(self):
        invalid = response(200, None)
        invalid.json.side_effect = ValueError
        self.session.post.return_value = invalid
        self.assertIs(bot.send_message(self.session, "chat", 2), bot.Delivery.UNKNOWN)

    def test_partial_run_attempts_each_recipient_once_and_preserves_successes(self):
        accepted = response(200, {"ok": True, "result": {"message_id": 321}})
        self.session.post.side_effect = [
            accepted, requests.ConnectionError(), accepted, accepted, accepted, accepted,
        ]
        chats = ["chat-" + str(i) for i in range(6)]
        with patch.object(bot, "TOKEN", "test-token"), patch.object(bot, "CHAT_IDS", chats):
            with patch.object(bot.requests, "Session") as factory:
                factory.return_value.__enter__.return_value = self.session
                self.assertEqual(bot.main(), 1)
        self.assertEqual([p.kwargs["data"]["chat_id"] for p in self.session.post.call_args_list], chats)
        self.assertIn("5/6 grup", self.output.getvalue())
        self.assertIn("Doręczenia nieustalone: 1", self.output.getvalue())


if __name__ == "__main__":
    unittest.main()
