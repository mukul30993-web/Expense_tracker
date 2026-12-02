# Expense Tracker

A modern **Expense Tracker** featuring a **Light Flask Web Dashboard**, **Mail Reports & Budget Alerts**, and a **Python CLI** backed by CSV storage.

## Features

- **Clean Professional Light UI**: Elevated card layout, responsive design, interactive SVG charts, and multi-currency display (`INR`, `USD`, `EUR`, `GBP`).
- **Mail Expense Reports**: Dedicated **Mail** modal to send formatted expense reports via SMTP, open directly in your default Mail app (`mailto:`), or copy the report to clipboard.
- **Budget & Email Alerts**: Set a spending limit and alert threshold (`%`), monitor progress visually, and send/trigger threshold email alerts.
- **Full CRUD & Filtering**: Add, Edit, and Delete expenses with client/server validation, quick category chips, search, category/date filters, sorting, and CSV export.

## Technologies

- Python 3, Flask, `smtplib`
- HTML5, CSS3, Vanilla JavaScript (SVG Charts)
- CSV Storage & OOP Architecture

## Run Web Dashboard

```bash
python app.py
```

Then open [http://127.0.0.1:5001](http://127.0.0.1:5001) (or the port printed in your terminal) in your browser.

## Run CLI Mode

```bash
python Expense_tracker/main.py
```

## Run Tests

```bash
python -m unittest discover -s tests -v
```
