import csv
import io
import os
import socket
import time
from datetime import datetime, timedelta
from flask import Flask, Response, jsonify, render_template, request

from Expense_tracker.alerts import (
    DEFAULT_CONFIG_PATH,
    EMAIL_REGEX,
    build_alert_content,
    build_mailto_url,
    evaluate_budget,
    load_budget_config,
    maybe_trigger_budget_alert,
    sanitize_config_for_client,
    save_budget_config,
    send_smtp_email,
)
from Expense_tracker.file_handle import CSV_HEADERS, read_expenses
from Expense_tracker.manager import ExpenseManager, NotFoundError, ValidationError
from Expense_tracker.reports import get_summary

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, "Expense_tracker", "templates")
STATIC_DIR = os.path.join(BASE_DIR, "Expense_tracker", "static")
ASSET_VERSION = str(int(time.time()))


def create_app(file_path=None, config_path=None):
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        template_folder=TEMPLATE_DIR,
        static_folder=STATIC_DIR,
    )
    app.config["TEMPLATES_AUTO_RELOAD"] = True
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

    manager = ExpenseManager(file_path=file_path) if file_path else ExpenseManager()
    budget_config_path = config_path or (
        os.path.join(os.path.dirname(os.path.abspath(file_path)), "budget_config.json")
        if file_path
        else DEFAULT_CONFIG_PATH
    )

    @app.after_request
    def disable_cache(response):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response

    def _current_overall_summary():
        all_expenses = read_expenses(manager.file_path)
        return all_expenses, get_summary(all_expenses)

    @app.route("/")
    def index():
        return render_template("index.html", v=ASSET_VERSION)

    @app.route("/api/expenses", methods=["GET"])
    def get_expenses():
        search = request.args.get("search", "").strip()
        category = request.args.get("category", "all").strip()
        date_from = request.args.get("date_from", "").strip()
        date_to = request.args.get("date_to", "").strip()
        sort_by = request.args.get("sort_by", "date_desc").strip()

        filtered = manager.list_expenses(
            search=search or None,
            category=category or None,
            date_from=date_from or None,
            date_to=date_to or None,
            sort_by=sort_by,
        )
        all_expenses, overall_summary = _current_overall_summary()
        categories = sorted({e.category for e in all_expenses}, key=str.lower)

        cfg = load_budget_config(budget_config_path)
        budget_state = evaluate_budget(overall_summary["total_amount"], cfg)

        return jsonify(
            {
                "expenses": [e.to_dict() for e in filtered],
                "summary": get_summary(filtered),
                "overall": overall_summary,
                "categories": categories,
                "budget": budget_state,
                "budget_config": sanitize_config_for_client(cfg),
            }
        )

    @app.route("/api/expenses", methods=["POST"])
    def add_expense():
        payload = request.get_json(silent=True) or {}
        currency_symbol = str(payload.get("currency_symbol") or "₹")
        try:
            expense = manager.create_expense(
                category=payload.get("category"),
                description=payload.get("description"),
                amount=payload.get("amount"),
                date=payload.get("date"),
            )
            _, overall_summary = _current_overall_summary()
            alert_info = maybe_trigger_budget_alert(
                overall_summary,
                config_path=budget_config_path,
                currency_symbol=currency_symbol,
            )
            return (
                jsonify(
                    {
                        "expense": expense.to_dict(),
                        "message": "Expense added successfully.",
                        "alert": alert_info,
                    }
                ),
                201,
            )
        except ValidationError as exc:
            return (
                jsonify({"error": str(exc), "field_errors": exc.field_errors}),
                400,
            )

    @app.route("/api/expenses/<int:expense_id>", methods=["PUT"])
    def edit_expense(expense_id):
        payload = request.get_json(silent=True) or {}
        currency_symbol = str(payload.get("currency_symbol") or "₹")
        try:
            expense = manager.update_expense(
                expense_id=expense_id,
                category=payload.get("category"),
                description=payload.get("description"),
                amount=payload.get("amount"),
                date=payload.get("date"),
            )
            _, overall_summary = _current_overall_summary()
            alert_info = maybe_trigger_budget_alert(
                overall_summary,
                config_path=budget_config_path,
                currency_symbol=currency_symbol,
            )
            return jsonify(
                {
                    "expense": expense.to_dict(),
                    "message": "Expense updated successfully.",
                    "alert": alert_info,
                }
            )
        except ValidationError as exc:
            return (
                jsonify({"error": str(exc), "field_errors": exc.field_errors}),
                400,
            )
        except NotFoundError as exc:
            return jsonify({"error": str(exc)}), 404

    @app.route("/api/expenses/<int:expense_id>", methods=["DELETE"])
    def remove_expense(expense_id):
        try:
            removed = manager.delete_expense(expense_id)
            return jsonify(
                {
                    "deleted": removed.to_dict(),
                    "message": "Expense deleted successfully.",
                }
            )
        except NotFoundError as exc:
            return jsonify({"error": str(exc)}), 404

    @app.route("/api/budget", methods=["GET"])
    def get_budget():
        _, overall_summary = _current_overall_summary()
        cfg = load_budget_config(budget_config_path)
        return jsonify(
            {
                "budget": evaluate_budget(overall_summary["total_amount"], cfg),
                "config": sanitize_config_for_client(cfg),
            }
        )

    @app.route("/api/budget", methods=["PUT"])
    def update_budget():
        payload = request.get_json(silent=True) or {}
        try:
            cfg = save_budget_config(payload, config_path=budget_config_path)
            _, overall_summary = _current_overall_summary()
            return jsonify(
                {
                    "budget": evaluate_budget(overall_summary["total_amount"], cfg),
                    "config": sanitize_config_for_client(cfg),
                    "message": "Budget & alert settings saved.",
                }
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/budget/send-alert", methods=["POST"])
    def trigger_manual_alert():
        payload = request.get_json(silent=True) or {}
        currency_symbol = str(payload.get("currency_symbol") or "₹")
        _, overall_summary = _current_overall_summary()
        cfg = load_budget_config(budget_config_path)
        budget_state = evaluate_budget(overall_summary["total_amount"], cfg)

        if not budget_state["enabled"]:
            return jsonify({"error": "Set a budget limit greater than 0 first."}), 400

        subject, text_body, html_body = build_alert_content(
            overall_summary, budget_state, currency_symbol=currency_symbol
        )
        mailto_url = build_mailto_url(
            cfg.get("recipient_email", ""), subject, text_body
        )

        sanitized = sanitize_config_for_client(cfg)
        if not cfg.get("recipient_email") or not sanitized["smtp_configured"]:
            return jsonify(
                {
                    "alert_sent": False,
                    "fallback_mailto": mailto_url,
                    "message": "SMTP not configured — use Mail App draft instead.",
                }
            )

        try:
            send_smtp_email(
                cfg["recipient_email"], subject, text_body, html_body, cfg
            )
            return jsonify(
                {
                    "alert_sent": True,
                    "fallback_mailto": mailto_url,
                    "message": f"Budget alert email sent to {cfg['recipient_email']}.",
                }
            )
        except Exception as exc:
            return (
                jsonify(
                    {
                        "alert_sent": False,
                        "error": str(exc),
                        "fallback_mailto": mailto_url,
                    }
                ),
                400,
            )

    @app.route("/api/mail/send", methods=["POST"])
    def send_report_mail():
        """Send an expense summary email directly via SMTP (with mailto fallback)."""
        payload = request.get_json(silent=True) or {}
        recipient = str(payload.get("recipient") or "").strip()
        subject = str(payload.get("subject") or "Expense Tracker Summary").strip()
        body = str(payload.get("body") or "").strip()

        if not recipient or not EMAIL_REGEX.match(recipient):
            return jsonify({"error": "Enter a valid recipient email address."}), 400
        if not body:
            return jsonify({"error": "Email message body cannot be empty."}), 400

        cfg = load_budget_config(budget_config_path)
        sanitized = sanitize_config_for_client(cfg)
        mailto_url = build_mailto_url(recipient, subject, body)

        if not sanitized["smtp_configured"]:
            return (
                jsonify(
                    {
                        "sent": False,
                        "error": "SMTP is not configured yet. Configure SMTP in Budget & Mail Settings, or click 'Open Mail App' / 'Copy Text'.",
                        "fallback_mailto": mailto_url,
                    }
                ),
                400,
            )

        escaped_body = (
            body.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\n", "<br>")
        )
        html_body = (
            "<div style='font-family:Inter,Segoe UI,Arial,sans-serif;max-width:600px;"
            "padding:20px;background:#f8fafc;color:#0f172a;border:1px solid #e2e8f0;border-radius:12px;'>"
            f"<h2 style='margin-top:0;color:#4f46e5;'>{subject}</h2>"
            f"<div style='font-size:14px;line-height:1.6;'>{escaped_body}</div>"
            "</div>"
        )

        try:
            send_smtp_email(recipient, subject, body, html_body, cfg)
            return jsonify({"sent": True, "message": f"Email sent to {recipient}."})
        except Exception as exc:
            return (
                jsonify({"sent": False, "error": str(exc), "fallback_mailto": mailto_url}),
                400,
            )

    @app.route("/api/expenses/export", methods=["GET"])
    def export_expenses():
        search = request.args.get("search", "").strip()
        category = request.args.get("category", "all").strip()
        date_from = request.args.get("date_from", "").strip()
        date_to = request.args.get("date_to", "").strip()
        sort_by = request.args.get("sort_by", "date_desc").strip()

        filtered = manager.list_expenses(
            search=search or None,
            category=category or None,
            date_from=date_from or None,
            date_to=date_to or None,
            sort_by=sort_by,
        )

        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(CSV_HEADERS)
        for exp in filtered:
            writer.writerow(exp.to_list())

        csv_content = buffer.getvalue()
        return Response(
            csv_content,
            mimetype="text/csv",
            headers={
                "Content-Disposition": "attachment; filename=expenses_export.csv"
            },
        )

    @app.route("/api/expenses/seed", methods=["POST"])
    def seed_demo_data():
        payload = request.get_json(silent=True) or {}
        currency_symbol = str(payload.get("currency_symbol") or "₹")
        today = datetime.now()
        samples = [
            ("Food & Dining", "Team lunch at Bistro Cafe", 680.00, 0),
            ("Transport", "Metro card recharge & cab", 420.50, 1),
            ("Bills & Utilities", "High-speed fiber internet bill", 1199.00, 2),
            ("Shopping", "Ergonomic wireless mouse", 1850.00, 3),
            ("Health", "Pharmacy vitamins & wellness", 540.00, 4),
            ("Entertainment", "Weekend movie & popcorn", 790.00, 5),
            ("Food & Dining", "Weekly groceries & fresh produce", 1430.00, 6),
        ]
        created = []
        for cat, desc, amt, days_ago in samples:
            date_str = (today - timedelta(days=days_ago)).strftime("%d-%m-%Y")
            created.append(manager.create_expense(cat, desc, amt, date_str).to_dict())

        _, overall_summary = _current_overall_summary()
        alert_info = maybe_trigger_budget_alert(
            overall_summary,
            config_path=budget_config_path,
            currency_symbol=currency_symbol,
        )
        return jsonify(
            {
                "created": created,
                "message": f"Loaded {len(created)} sample expenses.",
                "alert": alert_info,
            }
        ), 201

    return app


app = create_app()


def _is_port_in_use(host, port):
    """Return True if a server is already accepting or holding host:port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.25)
        if sock.connect_ex((host, port)) == 0:
            return True

    # Also test exclusive bind on Windows to avoid SO_REUSEADDR collisions
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind((host, port))
            return False
        except OSError:
            return True


def find_available_port(host="127.0.0.1", preferred_port=5001):
    """Find the first free port starting from preferred_port."""
    port = preferred_port
    while _is_port_in_use(host, port):
        port += 1
    return port


if __name__ == "__main__":
    host = "127.0.0.1"
    preferred = int(os.environ.get("PORT", 5001))
    port = find_available_port(host, preferred)
    if port != preferred:
        print(f"Port {preferred} is busy; starting Expense Tracker on port {port}.")
    app.run(host=host, port=port, debug=False)
