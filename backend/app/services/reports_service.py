import csv
import io
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.analytics.dashboard_revenue import (
    get_dashboard_overview,
    get_retention_cohort_analytics,
    get_revenue_sales_analytics,
)
from app.analytics.insights_engine import list_insights
from app.analytics.rfm import get_segmentation_overview
from app.ml.churn import get_churn_dashboard
from app.ml.clv import get_clv_dashboard
from app.models.customer import Customer
from app.models.operations import Report
from app.models.organization import Organization


REPORT_TYPES = [
    "Customer Overview Report",
    "Revenue Report",
    "Customer Segmentation Report",
    "Customer Retention Report",
    "Churn Prediction Report",
    "Customer Lifetime Value Report",
    "Sales Performance Report",
    "Product Performance Report",
]


def build_report_payload(
    db: Session,
    org_id: int,
    report_type: str,
    range_days: int = 90,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    segment: Optional[str] = None,
    category: Optional[str] = None,
    region: Optional[str] = None,
) -> Dict[str, Any]:
    org = db.query(Organization).filter(Organization.id == org_id).first()
    org_name = org.name if org else "InsightCRM Organization"

    dash = get_dashboard_overview(db, org_id, range_days=range_days, start_date=start_date, end_date=end_date)
    rev = get_revenue_sales_analytics(
        db, org_id, range_days=range_days, start_date=start_date, end_date=end_date,
        category=category, segment=segment, region=region,
    )
    seg = get_segmentation_overview(db, org_id)
    ret = get_retention_cohort_analytics(db, org_id)
    churn = get_churn_dashboard(db, org_id)
    clv = get_clv_dashboard(db, org_id)
    insights = list_insights(db, org_id)

    kpis: List[Dict[str, Any]] = []
    columns: List[str] = []
    rows: List[List[Any]] = []
    chart_series: List[Tuple[str, float]] = []
    observations: List[str] = [i["title"] + ": " + i["description"] for i in insights[:4]]
    definitions: Dict[str, str] = rev.get("metric_definitions", {})

    if report_type == "Customer Overview Report":
        kpis = [
            {"label": k["label"], "value": k["current_value"], "format": k["format"]}
            for k in dash["kpis"][:4]
        ]
        custs = db.query(Customer).filter(Customer.organization_id == org_id)
        if region:
            custs = custs.filter(Customer.region == region)
        cust_list = custs.order_by(Customer.total_revenue.desc()).limit(100).all()
        columns = ["ID", "Name", "Email", "Company", "Region", "Status", "Orders", "Revenue ($)"]
        rows = [
            [
                c.id,
                f"{c.first_name} {c.last_name}",
                c.email,
                c.company_name or "-",
                c.region or "-",
                c.status,
                c.total_purchases,
                round(c.total_revenue, 2),
            ]
            for c in cust_list
        ]
        chart_series = [(g["region"], g["customers"]) for g in dash["charts"]["geographic_distribution"][:6]]

    elif report_type == "Revenue Report":
        m = rev["metrics"]
        kpis = [
            {"label": "Gross Revenue", "value": m["gross_revenue"], "format": "currency"},
            {"label": "Refunds", "value": m["refunds"], "format": "currency"},
            {"label": "Net Revenue", "value": m["net_revenue"], "format": "currency"},
            {"label": "Avg Order Value", "value": m["average_order_value"], "format": "currency"},
        ]
        columns = ["Period", "Gross Revenue ($)", "Refunds ($)", "Net Revenue ($)", "Orders"]
        rows = [
            [s["period"], s["gross_revenue"], s["refunds"], s["net_revenue"], s["orders"]]
            for s in rev["charts"]["revenue_series"]
        ]
        chart_series = [(s["period"], s["net_revenue"]) for s in rev["charts"]["revenue_series"][-8:]]

    elif report_type == "Customer Segmentation Report":
        kpis = [
            {"label": "Segmented Customers", "value": seg["processed"], "format": "number"},
            {"label": "Top Segment", "value": seg["summary"][0]["segment"] if seg["summary"] else "N/A", "format": "text"},
            {"label": "Top Segment Share", "value": f"{seg['summary'][0]['revenue_share']}%" if seg["summary"] else "0%", "format": "text"},
            {"label": "Segments Active", "value": len(seg["summary"]), "format": "number"},
        ]
        columns = ["Segment", "Customers", "Share (%)", "Total Revenue ($)", "Avg Spend ($)", "Avg Orders"]
        rows = [
            [s["segment"], s["customer_count"], s["customer_share"], s["total_revenue"], s["avg_monetary"], s["avg_frequency"]]
            for s in seg["summary"]
        ]
        chart_series = [(s["segment"][:14], s["total_revenue"]) for s in seg["summary"][:6]]

    elif report_type == "Customer Retention Report":
        rm = ret["metrics"]
        kpis = [
            {"label": "Retention Rate", "value": rm["retention_rate"], "format": "percent"},
            {"label": "Churn Rate", "value": rm["churn_rate"], "format": "percent"},
            {"label": "Repeat Purchase Rate", "value": rm["repeat_purchase_rate"], "format": "percent"},
            {"label": "Cohorts Tracked", "value": len(ret["cohorts"]), "format": "number"},
        ]
        columns = ["Cohort", "Customers", "M0 (%)", "M1 (%)", "M2 (%)", "M3 (%)"]
        for c in ret["cohorts"]:
            p = {x["month_index"]: x["rate"] for x in c["periods"]}
            rows.append([c["cohort"], c["size"], p.get(0, "-"), p.get(1, "-"), p.get(2, "-"), p.get(3, "-")])
        chart_series = [(t["month"], t["retention_rate"]) for t in ret["trends"][-8:]]

    elif report_type == "Churn Prediction Report":
        rs = churn["risk_summary"]
        kpis = [
            {"label": "Scored Customers", "value": rs.get("total_scored", 0), "format": "number"},
            {"label": "High Risk", "value": rs.get("high_risk", 0), "format": "number"},
            {"label": "Medium Risk", "value": rs.get("medium_risk", 0), "format": "number"},
            {"label": "Confirmed Churn", "value": rs.get("confirmed_churn", 0), "format": "number"},
        ]
        columns = ["Customer", "Company", "Revenue ($)", "Churn Prob (%)", "Risk Level", "Confirmed"]
        rows = [
            [
                c["name"],
                c["company_name"] or "-",
                c["total_revenue"],
                round(c["churn_probability"] * 100, 1),
                c["risk_level"].upper(),
                "Yes" if c["confirmed_churn"] else "No",
            ]
            for c in churn["customers"][:80]
        ]
        chart_series = [
            ("High Risk", rs.get("high_risk", 0)),
            ("Medium Risk", rs.get("medium_risk", 0)),
            ("Low Risk", rs.get("low_risk", 0)),
        ]

    elif report_type == "Customer Lifetime Value Report":
        cs = clv["summary"]
        kpis = [
            {"label": "Avg Historical Value", "value": cs.get("avg_historical_value", 0), "format": "currency"},
            {"label": "Avg Projected 12m", "value": cs.get("avg_predicted_future_value", 0), "format": "currency"},
            {"label": "Avg Estimated CLV", "value": cs.get("avg_total_clv", 0), "format": "currency"},
            {"label": "High-Value Accounts", "value": cs.get("high_value_customers", 0), "format": "number"},
        ]
        columns = ["Customer", "Segment", "Region", "Historical ($)", "Projected 12m ($)", "Total Est. CLV ($)", "Tier"]
        rows = [
            [
                c["name"],
                c["segment"],
                c["region"],
                c["historical_value"],
                c["predicted_future_value"],
                c["total_estimated_clv"],
                c["value_tier"].upper(),
            ]
            for c in clv["customers"][:80]
        ]
        chart_series = [(s["segment"][:14], s["avg_clv"]) for s in clv["by_segment"][:6]]
        definitions["CLV Disclaimer"] = clv.get("limitations", "")

    elif report_type == "Sales Performance Report":
        m = rev["metrics"]
        kpis = [
            {"label": "Net Revenue", "value": m["net_revenue"], "format": "currency"},
            {"label": "Total Orders", "value": m["total_orders"], "format": "number"},
            {"label": "Repeat Rate", "value": m["repeat_purchase_rate_pct"], "format": "percent"},
            {"label": "Rev / Customer", "value": m["revenue_per_customer"], "format": "currency"},
        ]
        columns = ["Region", "Net Revenue ($)", "Orders"]
        rows = [[r["region"], r["revenue"], r["orders"]] for r in rev["charts"]["by_region"]]
        chart_series = [(r["region"][:14], r["revenue"]) for r in rev["charts"]["by_region"][:6]]

    else:  # Product Performance Report
        kpis = [
            {"label": "Categories", "value": len(rev["charts"]["by_category"]), "format": "number"},
            {"label": "Top Products", "value": len(rev["charts"]["by_product"]), "format": "number"},
            {"label": "Net Revenue", "value": rev["metrics"]["net_revenue"], "format": "currency"},
            {"label": "Refund Rate", "value": rev["metrics"]["refund_rate_pct"], "format": "percent"},
        ]
        columns = ["Product", "Category", "Units Sold", "Revenue ($)"]
        rows = [
            [p["name"], p["category"], p["units"], p["revenue"]]
            for p in rev["charts"]["by_product"]
        ]
        chart_series = [(p["name"][:14], p["revenue"]) for p in rev["charts"]["by_product"][:6]]

    return {
        "organization_name": org_name,
        "report_type": report_type,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "filters": {
            "range": rev["range_label"],
            "segment": segment or "All",
            "category": category or "All",
            "region": region or "All",
        },
        "kpis": kpis,
        "columns": columns,
        "rows": rows,
        "chart_series": chart_series,
        "observations": observations or ["All calculations are derived directly from live database transactions."],
        "definitions": definitions,
    }


def _fmt_kpi_val(kpi: Dict[str, Any]) -> str:
    val = kpi["value"]
    fmt = kpi.get("format", "text")
    if isinstance(val, str):
        return val
    if fmt == "currency":
        return f"${val:,.2f}"
    if fmt == "percent":
        return f"{val:.1f}%"
    return f"{int(val):,}" if isinstance(val, (int, float)) and val == int(val) else f"{val:,.2f}"


def generate_pdf_bytes(payload: Dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ICRMTitle", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#0F172A"), spaceAfter=4
    )
    subtitle_style = ParagraphStyle(
        "ICRMSub", parent=styles["Normal"], fontSize=9.5, textColor=colors.HexColor("#475569"), spaceAfter=12
    )
    section_style = ParagraphStyle(
        "ICRMSection", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#1E3A8A"), spaceBefore=12, spaceAfter=6
    )

    story = []
    # Branding header banner
    header_table = Table(
        [[Paragraph("<b>InsightCRM</b> &nbsp;|&nbsp; Turn Customer Data Into Business Decisions.", ParagraphStyle("Hdr", fontSize=10, textColor=colors.white))]],
        colWidths=[7.2 * inch],
    )
    header_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ])
    )
    story.append(header_table)
    story.append(Spacer(1, 10))

    story.append(Paragraph(payload["report_type"], title_style))
    f = payload["filters"]
    story.append(
        Paragraph(
            f"Organization: <b>{payload['organization_name']}</b> &nbsp;|&nbsp; "
            f"Generated: {payload['generated_at']} &nbsp;|&nbsp; "
            f"Filters: Range={f['range']}, Segment={f['segment']}, Category={f['category']}, Region={f['region']}",
            subtitle_style,
        )
    )

    # KPI Summary grid
    if payload["kpis"]:
        story.append(Paragraph("Executive KPI Summary", section_style))
        kpi_cells = [
            Paragraph(f"<font size=8 color='#64748B'>{k['label']}</font><br/><b><font size=12 color='#0F172A'>{_fmt_kpi_val(k)}</font></b>", styles["Normal"])
            for k in payload["kpis"][:4]
        ]
        while len(kpi_cells) < 4:
            kpi_cells.append("")
        kt = Table([kpi_cells], colWidths=[1.8 * inch] * 4)
        kt.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ])
        )
        story.append(kt)

    # Chart
    series = payload.get("chart_series", [])
    if series and any(v > 0 for _, v in series):
        story.append(Paragraph("Visual Breakdown", section_style))
        drawing = Drawing(480, 155)
        bc = VerticalBarChart()
        bc.x = 45
        bc.y = 25
        bc.height = 110
        bc.width = 415
        bc.data = [[float(v) for _, v in series]]
        bc.categoryAxis.categoryNames = [str(lbl) for lbl, _ in series]
        bc.categoryAxis.labels.fontSize = 7
        bc.valueAxis.labels.fontSize = 7
        bc.valueAxis.valueMin = 0
        bc.bars[0].fillColor = colors.HexColor("#2563EB")
        drawing.add(bc)
        story.append(drawing)

    # Analytical Observations
    story.append(Paragraph("Analytical Observations", section_style))
    for obs in payload["observations"]:
        story.append(Paragraph(f"• {obs}", ParagraphStyle("Obs", parent=styles["Normal"], fontSize=9, spaceAfter=3)))

    # Data Table
    if payload["columns"] and payload["rows"]:
        story.append(Paragraph("Detailed Records", section_style))
        table_data = [payload["columns"]] + [[str(cell) for cell in row] for row in payload["rows"][:40]]
        col_w = (7.2 * inch) / len(payload["columns"])
        dt = Table(table_data, colWidths=[col_w] * len(payload["columns"]), repeatRows=1)
        dt.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ])
        )
        story.append(dt)

    # Metric Definitions
    if payload.get("definitions"):
        story.append(Paragraph("Metric Definitions & Governance", section_style))
        for k, v in payload["definitions"].items():
            story.append(Paragraph(f"<b>{k}:</b> {v}", ParagraphStyle("Def", parent=styles["Normal"], fontSize=8, textColor=colors.HexColor("#475569"), spaceAfter=2)))

    doc.build(story)
    buf.seek(0)
    return buf.read()


def generate_excel_bytes(payload: Dict[str, Any]) -> bytes:
    wb = openpyxl.Workbook()
    ws_summary = wb.active
    ws_summary.title = "Executive Summary"

    navy_fill = PatternFill("solid", fgColor="0F172A")
    blue_fill = PatternFill("solid", fgColor="1E3A8A")
    white_bold = Font(color="FFFFFF", bold=True, size=11)

    ws_summary["A1"] = f"InsightCRM — {payload['report_type']}"
    ws_summary["A1"].font = Font(bold=True, size=14, color="0F172A")
    ws_summary["A2"] = f"Organization: {payload['organization_name']} | Generated: {payload['generated_at']}"
    ws_summary["A3"] = f"Filters: {json.dumps(payload['filters'])}"

    ws_summary["A5"] = "KPI"
    ws_summary["B5"] = "Value"
    for cell in (ws_summary["A5"], ws_summary["B5"]):
        cell.fill = navy_fill
        cell.font = white_bold

    row_idx = 6
    for k in payload["kpis"]:
        ws_summary[f"A{row_idx}"] = k["label"]
        ws_summary[f"B{row_idx}"] = _fmt_kpi_val(k)
        row_idx += 1

    row_idx += 1
    ws_summary[f"A{row_idx}"] = "Analytical Observations"
    ws_summary[f"A{row_idx}"].font = Font(bold=True, size=11, color="1E3A8A")
    for obs in payload["observations"]:
        row_idx += 1
        ws_summary[f"A{row_idx}"] = obs

    ws_data = wb.create_sheet("Data Table")
    if payload["columns"]:
        ws_data.append(payload["columns"])
        for c_idx in range(1, len(payload["columns"]) + 1):
            cell = ws_data.cell(row=1, column=c_idx)
            cell.fill = blue_fill
            cell.font = white_bold
            cell.alignment = Alignment(horizontal="center")
        for r in payload["rows"]:
            ws_data.append(r)

    ws_defs = wb.create_sheet("Metric Definitions")
    ws_defs.append(["Metric", "Definition"])
    for k, v in payload.get("definitions", {}).items():
        ws_defs.append([k, v])

    for ws in (ws_summary, ws_data, ws_defs):
        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col), default=12)
            ws.column_dimensions[col[0].column_letter].width = min(50, max(14, max_len + 3))

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.read()


def generate_csv_bytes(payload: Dict[str, Any]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    if payload["columns"]:
        writer.writerow(payload["columns"])
    for r in payload["rows"]:
        writer.writerow(r)
    return buf.getvalue().encode("utf-8")


def record_report_history(
    db: Session,
    org_id: int,
    user_id: int,
    payload: Dict[str, Any],
    fmt: str,
) -> Report:
    rpt = Report(
        organization_id=org_id,
        created_by_id=user_id,
        report_type=payload["report_type"],
        title=f"{payload['report_type']} ({payload['filters']['range']})",
        format=fmt,
        filters_json=json.dumps(payload["filters"]),
        summary_json=json.dumps(payload["kpis"]),
    )
    db.add(rpt)
    db.commit()
    db.refresh(rpt)
    return rpt
