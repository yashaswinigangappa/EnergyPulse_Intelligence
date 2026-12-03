"""Parameterized query filtering plus CSV and PDF export for EnergyPulse reports."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


LATEST_SENTIMENT_JOIN = """
LEFT JOIN (
  SELECT sr1.feedback_id, sr1.sentiment, sr1.confidence, sr1.model_version, sr1.analyzed_at
  FROM sentiment_results sr1
  INNER JOIN (
    SELECT feedback_id, MAX(result_id) AS max_result_id
    FROM sentiment_results
    GROUP BY feedback_id
  ) latest ON sr1.result_id = latest.max_result_id
) sr ON sr.feedback_id = f.feedback_id
"""


def build_feedback_filters(filters: dict[str, Any]) -> tuple[str, list[Any]]:
    """Build a parameterized SQL WHERE clause from validated report/query filters."""
    clauses: list[str] = []
    params: list[Any] = []

    if filters.get("date_from"):
        clauses.append("DATE(f.submitted_at) >= %s")
        params.append(filters["date_from"])
    if filters.get("date_to"):
        clauses.append("DATE(f.submitted_at) <= %s")
        params.append(filters["date_to"])
    if filters.get("state"):
        clauses.append("f.state = %s")
        params.append(filters["state"])
    if filters.get("district"):
        clauses.append("f.district = %s")
        params.append(filters["district"])
    if filters.get("sentiment"):
        clauses.append("sr.sentiment = %s")
        params.append(filters["sentiment"])
    if filters.get("issue_category"):
        clauses.append("f.issue_category = %s")
        params.append(filters["issue_category"])
    if filters.get("source"):
        clauses.append("f.source = %s")
        params.append(filters["source"])
    if filters.get("search"):
        escaped = (
            str(filters["search"])
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        clauses.append("f.feedback_text LIKE %s")
        params.append(f"%{escaped}%")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


def sanitize_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula injection (=, +, -, @) on exported text."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@"):
        return f"'{text}"
    return text


def render_csv_report(rows: list[dict[str, Any]]) -> bytes:
    """Serialize report rows to UTF-8 CSV bytes."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    headers = [
        "feedback_id",
        "submitted_at",
        "source",
        "state",
        "district",
        "issue_category",
        "sentiment",
        "confidence",
        "model_version",
        "feedback_text",
    ]
    writer.writerow(headers)
    for row in rows:
        writer.writerow([sanitize_csv_cell(row.get(h)) for h in headers])
    return buf.getvalue().encode("utf-8")


def render_pdf_report(rows: list[dict[str, Any]], filters: dict[str, Any]) -> bytes:
    """Render an executive PDF report using ReportLab with explicit methodology note."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), topMargin=28, bottomMargin=28, leftMargin=28, rightMargin=28)
    styles = getSampleStyleSheet()
    elements: list[Any] = []

    elements.append(Paragraph("EnergyPulse Intelligence — Sentiment & Issue Report", styles["Title"]))
    elements.append(
        Paragraph(
            f"Generated UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} | Total Matching Records: {len(rows)}",
            styles["Normal"],
        )
    )
    elements.append(
        Paragraph(
            "Note: Sentiment analysis reflects customer-submitted text and does not confirm physical grid outages or equipment faults. Rows marked source='synthetic' are non-production development data.",
            styles["Italic"],
        )
    )
    active_filters = ", ".join(f"{k}={v}" for k, v in filters.items() if v) or "None"
    elements.append(Paragraph(f"Active Filters: {active_filters}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    table_data = [["ID", "Date", "Source", "Location", "Issue", "Sentiment", "Conf.", "Feedback Snippet"]]
    for row in rows[:200]:
        loc = f"{row.get('state', '')} / {row.get('district', '')}"
        snippet = str(row.get("feedback_text", ""))[:85]
        conf = f"{float(row['confidence']):.2f}" if row.get("confidence") is not None else "-"
        table_data.append(
            [
                str(row.get("feedback_id", "")),
                str(row.get("submitted_at", ""))[:16],
                str(row.get("source", "")),
                loc[:30],
                str(row.get("issue_category") or "unspecified"),
                str(row.get("sentiment") or "pending"),
                conf,
                snippet,
            ]
        )

    tbl = Table(table_data, colWidths=[34, 86, 56, 110, 92, 62, 40, 290], repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elements.append(tbl)
    doc.build(elements)
    return buf.getvalue()
