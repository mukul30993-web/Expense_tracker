from datetime import datetime
from email.message import EmailMessage
import json
import os
import re
import smtplib
import socket
import ssl
from urllib.parse import quote

try:
    from .file_handle import BASE_DIR
except ImportError:
    from file_handle import BASE_DIR

DEFAULT_CONFIG_PATH = os.path.join(BASE_DIR, "budget_config.json")
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

DEFAULT_CONFIG = {
    "budget_limit": 0.0,
    "alert_threshold_pct": 80,
    "recipient_email": "",
    "auto_email_enabled": True,
    "smtp_host": "",
    "smtp_port": 587,
    "smtp_user": "",
    "smtp_password": "",
    "last_alert_sent_at": "",
    "last_alert_total": 0.0,
}


def load_budget_config(config_path=DEFAULT_CONFIG_PATH):
    """Load persisted budget and alert configuration merged with defaults."""
    config = dict(DEFAULT_CONFIG)
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as file:
                stored = json.load(file)
                if isinstance(stored, dict):
                    config.update(stored)
        except (OSError, json.JSONDecodeError):
            pass
    return config


def save_budget_config(payload, config_path=DEFAULT_CONFIG_PATH):
    """Validate and save budget and email alert settings."""
    current = load_budget_config(config_path)

    raw_limit = payload.get("budget_limit", current["budget_limit"])
    try:
        budget_limit = round(float(raw_limit or 0), 2)
    except (ValueError, TypeError) as exc:
        raise ValueError("Budget limit must be a valid number.") from exc
    if budget_limit < 0:
        raise ValueError("Budget limit cannot be negative.")

    raw_threshold = payload.get("alert_threshold_pct", current["alert_threshold_pct"])
    try:
        threshold = int(raw_threshold)
    except (ValueError, TypeError) as exc:
        raise ValueError("Alert threshold must be a whole percentage.") from exc
    if threshold < 1 or threshold > 200:
        raise ValueError("Alert threshold must be between 1% and 200%.")

    recipient_email = str(
        payload.get("recipient_email", current["recipient_email"]) or ""
    ).strip()
    if recipient_email and not EMAIL_REGEX.match(recipient_email):
        raise ValueError("Enter a valid recipient email address.")

    auto_email_enabled = bool(
        payload.get("auto_email_enabled", current["auto_email_enabled"])
    )
    smtp_host = str(payload.get("smtp_host", current["smtp_host"]) or "").strip()
    smtp_user = str(payload.get("smtp_user", current["smtp_user"]) or "").strip()

    raw_port = payload.get("smtp_port", current["smtp_port"])
    try:
        smtp_port = int(raw_port or 587)
    except (ValueError, TypeError) as exc:
        raise ValueError("SMTP port must be a valid integer.") from exc
    if smtp_port < 1 or smtp_port > 65535:
        raise ValueError("SMTP port must be between 1 and 65535.")

    # Preserve existing password if omitted or left blank unless explicitly cleared
    if payload.get("clear_smtp_password"):
        smtp_password = ""
    elif "smtp_password" in payload and str(payload["smtp_password"]).strip():
        smtp_password = str(payload["smtp_password"]).strip()
    else:
        smtp_password = current.get("smtp_password", "")

    updated = {
        "budget_limit": budget_limit,
        "alert_threshold_pct": threshold,
        "recipient_email": recipient_email,
        "auto_email_enabled": auto_email_enabled,
        "smtp_host": smtp_host,
        "smtp_port": smtp_port,
        "smtp_user": smtp_user,
        "smtp_password": smtp_password,
        "last_alert_sent_at": current.get("last_alert_sent_at", ""),
        "last_alert_total": current.get("last_alert_total", 0.0),
    }

    with open(config_path, "w", encoding="utf-8") as file:
        json.dump(updated, file, indent=2)

    return updated


def sanitize_config_for_client(config):
    """Return budget config safe for frontend consumption (never expose password)."""
    effective_host = config.get("smtp_host") or os.environ.get("SMTP_HOST", "")
    effective_user = config.get("smtp_user") or os.environ.get("SMTP_USER", "")
    effective_pass = config.get("smtp_password") or os.environ.get("SMTP_PASSWORD", "")

    return {
        "budget_limit": config.get("budget_limit", 0.0),
        "alert_threshold_pct": config.get("alert_threshold_pct", 80),
        "recipient_email": config.get("recipient_email", ""),
        "auto_email_enabled": config.get("auto_email_enabled", True),
        "smtp_host": config.get("smtp_host", ""),
        "smtp_port": config.get("smtp_port", 587),
        "smtp_user": config.get("smtp_user", ""),
        "has_smtp_password": bool(config.get("smtp_password")),
        "smtp_configured": bool(effective_host and effective_user and effective_pass),
        "last_alert_sent_at": config.get("last_alert_sent_at", ""),
    }


def evaluate_budget(total_spend, config):
    """Compute budget utilization metrics and threshold alert state."""
    limit = float(config.get("budget_limit") or 0.0)
    threshold = int(config.get("alert_threshold_pct") or 80)

    if limit <= 0:
        return {
            "enabled": False,
            "budget_limit": 0.0,
            "alert_threshold_pct": threshold,
            "total_spend": round(total_spend, 2),
            "remaining": 0.0,
            "percent_used": 0.0,
            "status": "disabled",
            "alert_triggered": False,
        }

    percent_used = round((total_spend / limit) * 100, 1)
    remaining = round(limit - total_spend, 2)

    if percent_used >= 100:
        status = "exceeded"
    elif percent_used >= threshold:
        status = "warning"
    else:
        status = "ok"

    return {
        "enabled": True,
        "budget_limit": limit,
        "alert_threshold_pct": threshold,
        "total_spend": round(total_spend, 2),
        "remaining": remaining,
        "percent_used": percent_used,
        "status": status,
        "alert_triggered": percent_used >= threshold,
    }


def build_alert_content(summary, budget_state, currency_symbol="₹"):
    """Build subject, plain-text body, and HTML body for a budget alert email."""
    total = budget_state["total_spend"]
    limit = budget_state["budget_limit"]
    pct = budget_state["percent_used"]
    status_label = "EXCEEDED" if budget_state["status"] == "exceeded" else "APPROACHING LIMIT"

    subject = (
        f"[Expense Tracker Alert] Budget {status_label}: "
        f"{currency_symbol}{total:,.2f} / {currency_symbol}{limit:,.2f} ({pct}%)"
    )

    breakdown = summary.get("category_breakdown", [])[:5]
    cat_lines = "\n".join(
        f"  - {item['category']}: {currency_symbol}{item['total']:,.2f} ({item['percentage']}%)"
        for item in breakdown
    ) or "  - No category data available"

    text_body = (
        f"Expense Tracker Budget Alert ({status_label})\n"
        f"{'=' * 48}\n"
        f"Total Spend:   {currency_symbol}{total:,.2f}\n"
        f"Budget Limit:  {currency_symbol}{limit:,.2f}\n"
        f"Utilization:   {pct}% (Alert threshold: {budget_state['alert_threshold_pct']}%)\n"
        f"Transactions:  {summary.get('expense_count', 0)}\n\n"
        f"Top Spending Categories:\n{cat_lines}\n\n"
        f"Generated at {datetime.now().strftime('%d-%m-%Y %H:%M')}\n"
    )

    cat_rows_html = "".join(
        f"<tr><td style='padding:6px 10px;border-bottom:1px solid #e2e8f0;'>{item['category']}</td>"
        f"<td style='padding:6px 10px;border-bottom:1px solid #e2e8f0;text-align:right;font-weight:600;'>"
        f"{currency_symbol}{item['total']:,.2f} ({item['percentage']}%)</td></tr>"
        for item in breakdown
    )

    accent = "#ef4444" if budget_state["status"] == "exceeded" else "#f59e0b"
    html_body = f"""
    <div style="font-family:Inter,Segoe UI,Arial,sans-serif;max-width:560px;margin:0 auto;padding:24px;background:#0f172a;color:#f8fafc;border-radius:14px;">
      <div style="border-left:4px solid {accent};padding-left:14px;margin-bottom:18px;">
        <h2 style="margin:0;font-size:18px;color:#ffffff;">Budget Alert: {status_label}</h2>
        <p style="margin:4px 0 0;color:#94a3b8;font-size:13px;">Generated on {datetime.now().strftime('%d-%m-%Y at %H:%M')}</p>
      </div>
      <div style="background:#1e293b;padding:16px;border-radius:10px;margin-bottom:16px;">
        <p style="margin:0 0 6px;font-size:14px;"><strong>Total Spend:</strong> {currency_symbol}{total:,.2f}</p>
        <p style="margin:0 0 6px;font-size:14px;"><strong>Budget Limit:</strong> {currency_symbol}{limit:,.2f}</p>
        <p style="margin:0;font-size:14px;"><strong>Utilization:</strong> <span style="color:{accent};font-weight:700;">{pct}%</span></p>
      </div>
      <table style="width:100%;border-collapse:collapse;background:#ffffff;color:#0f172a;border-radius:8px;overflow:hidden;font-size:13px;">
        <thead>
          <tr style="background:#f1f5f9;text-align:left;">
            <th style="padding:8px 10px;">Category</th>
            <th style="padding:8px 10px;text-align:right;">Spend</th>
          </tr>
        </thead>
        <tbody>{cat_rows_html}</tbody>
      </table>
    </div>
    """
    return subject, text_body, html_body


def build_mailto_url(recipient, subject, body):
    """Construct a standards-compliant mailto: URL."""
    to_part = quote(recipient or "")
    return f"mailto:{to_part}?subject={quote(subject)}&body={quote(body)}"


class _FastIPv4SMTP(smtplib.SMTP):
    """SMTP client that prefers IPv4 to avoid slow IPv6 fallback timeouts."""

    def _get_socket(self, host, port, timeout):
        try:
            addr_info = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
            if addr_info:
                ip = addr_info[0][4][0]
                return socket.create_connection((ip, port), timeout, self.source_address)
        except OSError:
            pass
        return super()._get_socket(host, port, timeout)


class _FastIPv4SMTPSSL(smtplib.SMTP_SSL):
    """SMTP_SSL client that prefers IPv4 while preserving TLS server_hostname."""

    def _get_socket(self, host, port, timeout):
        try:
            addr_info = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
            if addr_info:
                ip = addr_info[0][4][0]
                new_socket = socket.create_connection((ip, port), timeout, self.source_address)
                return self.context.wrap_socket(new_socket, server_hostname=self._host)
        except OSError:
            pass
        return super()._get_socket(host, port, timeout)


def _send_via_port(smtp_host, smtp_port, smtp_user, smtp_password, msg, context):
    """Connect, authenticate, and send EmailMessage via SSL (465) or STARTTLS (587)."""
    if smtp_port == 465:
        with _FastIPv4SMTPSSL(smtp_host, smtp_port, context=context, timeout=30) as server:
            server.ehlo()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
    else:
        with _FastIPv4SMTP(smtp_host, smtp_port, timeout=30) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)


def send_smtp_email(recipient, subject, text_body, html_body, config):
    """Send an email via SMTP using config values or environment variable fallbacks."""
    smtp_host = config.get("smtp_host") or os.environ.get("SMTP_HOST", "")
    smtp_port = int(config.get("smtp_port") or os.environ.get("SMTP_PORT", 587))
    smtp_user = config.get("smtp_user") or os.environ.get("SMTP_USER", "")
    smtp_password = config.get("smtp_password") or os.environ.get("SMTP_PASSWORD", "")

    if "gmail.com" in smtp_host.lower():
        smtp_password = smtp_password.replace(" ", "")

    if not recipient:
        raise ValueError("Recipient email is required to send an alert.")
    if not smtp_host or not smtp_user or not smtp_password:
        raise ValueError(
            "SMTP settings are incomplete (host, user, and password/app password required)."
        )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = smtp_user
    msg["To"] = recipient
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    context = ssl.create_default_context()
    is_gmail = "gmail.com" in smtp_host.lower()
    gmail_hint = ""
    if is_gmail and len(smtp_password) != 16:
        gmail_hint = (
            f" Note: Gmail requires a 16-character App Password (yours is {len(smtp_password)} characters). "
            "Create one at myaccount.google.com/apppasswords."
        )

    try:
        _send_via_port(smtp_host, smtp_port, smtp_user, smtp_password, msg, context)
    except smtplib.SMTPAuthenticationError as exc:
        raise ValueError(
            "SMTP login failed. Check your sender email and App Password." + gmail_hint
        ) from exc
    except smtplib.SMTPServerDisconnected as exc:
        # If STARTTLS port 587 was reset/dropped (e.g. firewall/AV), retry over SSL port 465
        if smtp_port != 465:
            try:
                _send_via_port(smtp_host, 465, smtp_user, smtp_password, msg, context)
                return
            except smtplib.SMTPAuthenticationError as auth_exc:
                raise ValueError(
                    "SMTP login failed. Check your sender email and App Password." + gmail_hint
                ) from auth_exc
            except Exception as fallback_exc:
                raise ValueError(
                    f"SMTP login/connection closed on ports {smtp_port} and 465 ({fallback_exc})."
                    + gmail_hint
                    + " You can also click 'Open Mail App' or 'Copy Text'."
                ) from fallback_exc
        raise ValueError(
            f"SMTP login/connection closed ({exc})."
            + gmail_hint
            + " You can also click 'Open Mail App' or 'Copy Text'."
        ) from exc


def maybe_trigger_budget_alert(
    summary,
    config_path=DEFAULT_CONFIG_PATH,
    currency_symbol="₹",
    force=False,
):
    """Evaluate budget threshold and optionally send an SMTP alert email."""
    config = load_budget_config(config_path)
    budget_state = evaluate_budget(summary.get("total_amount", 0.0), config)
    subject, text_body, html_body = build_alert_content(
        summary, budget_state, currency_symbol=currency_symbol
    )
    mailto_url = build_mailto_url(config.get("recipient_email", ""), subject, text_body)

    result = {
        "budget": budget_state,
        "alert_sent": False,
        "alert_error": None,
        "mailto_url": mailto_url,
    }

    if not budget_state["enabled"] or not budget_state["alert_triggered"]:
        return result

    if not force and not config.get("auto_email_enabled", True):
        return result

    # Avoid duplicate automatic emails for identical spend totals
    last_total = float(config.get("last_alert_total") or 0.0)
    if not force and abs(last_total - budget_state["total_spend"]) < 0.01:
        return result

    sanitized = sanitize_config_for_client(config)
    if not config.get("recipient_email") or not sanitized["smtp_configured"]:
        if force:
            result["alert_error"] = (
                "SMTP credentials or recipient email not configured; use the Mail Client button instead."
            )
        return result

    try:
        send_smtp_email(
            config["recipient_email"], subject, text_body, html_body, config
        )
        config["last_alert_sent_at"] = datetime.now().isoformat(timespec="seconds")
        config["last_alert_total"] = budget_state["total_spend"]
        with open(config_path, "w", encoding="utf-8") as file:
            json.dump(config, file, indent=2)
        result["alert_sent"] = True
    except Exception as exc:
        result["alert_error"] = str(exc)

    return result
