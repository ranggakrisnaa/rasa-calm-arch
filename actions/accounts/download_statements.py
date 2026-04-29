import csv
import io
import os
from datetime import datetime
from typing import Any, Dict, List, Text

from rasa_sdk import Action, Tracker
from rasa_sdk.events import SlotSet
from rasa_sdk.executor import CollectingDispatcher

from actions.db import get_account, get_transactions

STATEMENTS_DIR = "statements"
FILE_SERVER_URL = "http://localhost:5034/statements"


def _parse_month_year(month_str: str, year_str: str):
    """Parse bulan dan tahun dari slot."""
    month_map = {
        "januari": 1, "februari": 2, "maret": 3, "april": 4,
        "mei": 5, "juni": 6, "juli": 7, "agustus": 8,
        "september": 9, "oktober": 10, "november": 11, "desember": 12,
        "january": 1, "february": 2, "march": 3, "may": 5,
        "june": 6, "july": 7, "august": 8, "september": 9,
        "october": 10, "november": 11, "december": 12,
    }
    month_num = month_map.get(month_str.lower(), 1)
    year_num = int(year_str)
    return month_num, year_num


def _generate_csv(transactions, account, month, year, month_str) -> str:
    os.makedirs(STATEMENTS_DIR, exist_ok=True)
    filename = f"{STATEMENTS_DIR}/statement_{account.account}_{month_str}_{year}.csv"

    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Tanggal", "Pengirim", "Penerima", "Jumlah", "Keterangan"])
        for t in transactions:
            writer.writerow([t.datetime, t.sender, t.recipient, t.amount, t.description])

    return filename


def _generate_pdf(transactions, account, month, year, month_str) -> str:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet

    os.makedirs(STATEMENTS_DIR, exist_ok=True)
    filename = f"{STATEMENTS_DIR}/statement_{account.account}_{month_str}_{year}.pdf"

    doc = SimpleDocTemplate(filename, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(f"Mutasi Rekening BRI", styles["Title"]))
    elements.append(Paragraph(f"Rekening: {account.account}", styles["Normal"]))
    elements.append(Paragraph(f"Periode: {month_str} {year}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    data = [["Tanggal", "Pengirim", "Penerima", "Jumlah", "Keterangan"]]
    for t in transactions:
        data.append([t.datetime[:10], t.sender, t.recipient, t.amount, t.description])

    if len(data) == 1:
        data.append(["-", "-", "-", "-", "Tidak ada transaksi"])

    table = Table(data, colWidths=[80, 80, 80, 60, 160])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f0f4f8")]),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (3, 0), (3, -1), "RIGHT"),
    ]))
    elements.append(table)

    doc.build(elements)
    return filename


class DownloadStatement(Action):
    def name(self) -> Text:
        return "action_download_statement"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        session_id = tracker.sender_id
        month_str = tracker.get_slot("statement_month") or "januari"
        year_str = tracker.get_slot("statement_year") or str(datetime.now().year)
        fmt = (tracker.get_slot("statement_format") or "pdf").lower()

        month_num, year_num = _parse_month_year(month_str, year_str)

        all_transactions = get_transactions(session_id)
        filtered = [
            t for t in all_transactions
            if datetime.fromisoformat(t.datetime).month == month_num
            and datetime.fromisoformat(t.datetime).year == year_num
        ]

        account = get_account(session_id)

        try:
            if fmt == "pdf":
                filepath = _generate_pdf(filtered, account, month_num, year_num, month_str)
            else:
                filepath = _generate_csv(filtered, account, month_num, year_num, month_str)

            filename = os.path.basename(filepath)
            download_url = f"{FILE_SERVER_URL}/{filename}"
            dispatcher.utter_message(
                text=f"Mutasi rekening {month_str} {year_num} ({fmt.upper()}) berhasil dibuat dengan {len(filtered)} transaksi.\n\nUnduh di sini: {download_url}"
            )
        except Exception as e:
            dispatcher.utter_message(
                text=f"Gagal membuat mutasi rekening: {str(e)}"
            )

        return [
            SlotSet("statement_month", None),
            SlotSet("statement_year", None),
            SlotSet("statement_format", None),
        ]
