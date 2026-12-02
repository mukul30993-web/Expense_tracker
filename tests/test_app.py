import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from app import create_app
from Expense_tracker.manager import ExpenseManager, NotFoundError, ValidationError


class ExpenseTrackerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.csv_path = os.path.join(self.temp_dir.name, "test_data.csv")
        self.config_path = os.path.join(self.temp_dir.name, "test_budget.json")
        self.app = create_app(file_path=self.csv_path, config_path=self.config_path)
        self.client = self.app.test_client()
        self.manager = ExpenseManager(file_path=self.csv_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_index_renders(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Expense Tracker", res.data)
        self.assertIn(b"Mail", res.data)
        self.assertIn(b"Budget Alert", res.data)
        self.assertNotIn(b"themeToggle", res.data)
        self.assertIn("no-store", res.headers.get("Cache-Control", ""))

    def test_crud_and_validation_api(self):
        res = self.client.get("/api/expenses")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["expenses"], [])
        self.assertEqual(data["summary"]["total_amount"], 0.0)

        bad_res = self.client.post(
            "/api/expenses",
            json={"category": "", "description": "", "amount": -5, "date": "bad-date"},
        )
        self.assertEqual(bad_res.status_code, 400)
        bad_data = bad_res.get_json()
        self.assertIn("category", bad_data["field_errors"])
        self.assertIn("description", bad_data["field_errors"])
        self.assertIn("amount", bad_data["field_errors"])
        self.assertIn("date", bad_data["field_errors"])

        create_res = self.client.post(
            "/api/expenses",
            json={
                "category": "Food & Dining",
                "description": "Lunch bowl",
                "amount": 320.5,
                "date": "2026-12-01",
            },
        )
        self.assertEqual(create_res.status_code, 201)
        created = create_res.get_json()["expense"]
        self.assertEqual(created["id"], 1)
        self.assertEqual(created["date"], "01-12-2026")
        self.assertEqual(created["amount"], 320.5)

        upd_res = self.client.put(
            f"/api/expenses/{created['id']}",
            json={
                "category": "Transport",
                "description": "Metro pass",
                "amount": 500,
                "date": "2026-12-02",
            },
        )
        self.assertEqual(upd_res.status_code, 200)
        updated = upd_res.get_json()["expense"]
        self.assertEqual(updated["category"], "Transport")
        self.assertEqual(updated["amount"], 500.0)

        export_res = self.client.get("/api/expenses/export?category=Transport")
        self.assertEqual(export_res.status_code, 200)
        self.assertIn(b"Metro pass", export_res.data)

        del_res = self.client.delete(f"/api/expenses/{created['id']}")
        self.assertEqual(del_res.status_code, 200)

        del_again = self.client.delete(f"/api/expenses/{created['id']}")
        self.assertEqual(del_again.status_code, 404)

    def test_budget_alert_and_mailto_fallback(self):
        # Invalid email rejected
        bad_cfg = self.client.put(
            "/api/budget",
            json={"budget_limit": 1000, "recipient_email": "not-an-email"},
        )
        self.assertEqual(bad_cfg.status_code, 400)

        # Save valid budget without SMTP -> fallback mailto available
        ok_cfg = self.client.put(
            "/api/budget",
            json={
                "budget_limit": 1000,
                "alert_threshold_pct": 80,
                "recipient_email": "user@example.com",
                "auto_email_enabled": True,
            },
        )
        self.assertEqual(ok_cfg.status_code, 200)
        cfg_data = ok_cfg.get_json()
        self.assertFalse(cfg_data["config"]["smtp_configured"])

        # Add expense exceeding 80% threshold
        add_res = self.client.post(
            "/api/expenses",
            json={
                "category": "Shopping",
                "description": "Headphones",
                "amount": 900,
                "date": "2026-12-03",
            },
        )
        self.assertEqual(add_res.status_code, 201)
        alert_info = add_res.get_json()["alert"]
        self.assertTrue(alert_info["budget"]["alert_triggered"])
        self.assertEqual(alert_info["budget"]["status"], "warning")
        self.assertFalse(alert_info["alert_sent"])
        self.assertTrue(alert_info["mailto_url"].startswith("mailto:user%40example.com"))

        # Manual send without SMTP returns fallback_mailto
        manual_res = self.client.post("/api/budget/send-alert", json={"currency_symbol": "₹"})
        self.assertEqual(manual_res.status_code, 200)
        self.assertIn("fallback_mailto", manual_res.get_json())

    @patch("Expense_tracker.alerts._FastIPv4SMTP")
    def test_budget_alert_sends_smtp_when_configured(self, mock_smtp_cls):
        mock_server = MagicMock()
        mock_smtp_cls.return_value.__enter__.return_value = mock_server

        save_res = self.client.put(
            "/api/budget",
            json={
                "budget_limit": 500,
                "alert_threshold_pct": 80,
                "recipient_email": "alerts@example.com",
                "auto_email_enabled": True,
                "smtp_host": "smtp.example.com",
                "smtp_port": 587,
                "smtp_user": "bot@example.com",
                "smtp_password": "secret-app-password",
            },
        )
        self.assertEqual(save_res.status_code, 200)
        saved_cfg = save_res.get_json()["config"]
        self.assertTrue(saved_cfg["has_smtp_password"])
        self.assertNotIn("smtp_password", saved_cfg)

        add_res = self.client.post(
            "/api/expenses",
            json={
                "category": "Bills & Utilities",
                "description": "Power bill",
                "amount": 550,
                "date": "2026-12-03",
            },
        )
        self.assertEqual(add_res.status_code, 201)
        alert_info = add_res.get_json()["alert"]
        self.assertTrue(alert_info["alert_sent"])
        self.assertEqual(alert_info["budget"]["status"], "exceeded")
        mock_server.starttls.assert_called_once()
        mock_server.login.assert_called_once_with("bot@example.com", "secret-app-password")
        mock_server.send_message.assert_called_once()

    @patch("Expense_tracker.alerts._FastIPv4SMTP")
    def test_direct_mail_report_endpoint(self, mock_smtp_cls):
        mock_server = MagicMock()
        mock_smtp_cls.return_value.__enter__.return_value = mock_server

        bad_res = self.client.post(
            "/api/mail/send",
            json={"recipient": "invalid", "subject": "Report", "body": "Summary"},
        )
        self.assertEqual(bad_res.status_code, 400)

        no_smtp_res = self.client.post(
            "/api/mail/send",
            json={"recipient": "friend@example.com", "subject": "Report", "body": "Summary"},
        )
        self.assertEqual(no_smtp_res.status_code, 400)
        self.assertIn("fallback_mailto", no_smtp_res.get_json())

        self.client.put(
            "/api/budget",
            json={
                "smtp_host": "smtp.example.com",
                "smtp_port": 587,
                "smtp_user": "bot@example.com",
                "smtp_password": "secret",
            },
        )
        ok_res = self.client.post(
            "/api/mail/send",
            json={"recipient": "friend@example.com", "subject": "Report", "body": "Summary"},
        )
        self.assertEqual(ok_res.status_code, 200)
        self.assertTrue(ok_res.get_json()["sent"])
        mock_server.send_message.assert_called_once()

    def test_id_monotonic_after_delete(self):
        e1 = self.manager.create_expense("Food", "Coffee", 100, "01-12-2026")
        e2 = self.manager.create_expense("Travel", "Bus", 50, "02-12-2026")
        self.manager.delete_expense(e1.expense_id)
        e3 = self.manager.create_expense("Food", "Tea", 40, "03-12-2026")
        self.assertEqual(e3.expense_id, e2.expense_id + 1)

    def test_manager_raises_on_invalid_and_missing(self):
        with self.assertRaises(ValidationError):
            self.manager.create_expense("Food", "Bad", 0)
        with self.assertRaises(NotFoundError):
            self.manager.delete_expense(999)


if __name__ == "__main__":
    unittest.main()
