"""
CityPulse Automated MIS Reporting Engine.
Generates 7 structured reports directly from persisted database records:
- daily_operations
- weekly_performance
- monthly_environmental
- traffic_congestion
- air_quality
- public_transport
- alert_summary
Exports to CSV, styled Excel (.xlsx), and formatted PDF (.pdf).
"""
import csv
import io
from datetime import timedelta
from typing import Any, Dict, List, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.utils import to_iso_ist, utc_now
from app.models.entities import (
    AirQualityObservation,
    GeographicLocation,
    ReportHistory,
    TrafficObservation,
    TransportObservation,
    TransportRoute,
    UrbanAlert,
    WeatherObservation,
)

REPORT_TYPES = {
    "daily_operations": "Daily City Operations Report",
    "weekly_performance": "Weekly Urban Performance Report",
    "monthly_environmental": "Monthly Environmental Report",
    "traffic_congestion": "Traffic Congestion Report",
    "air_quality": "Air Quality Report",
    "public_transport": "Public Transport Report",
    "alert_summary": "Urban Alert Summary",
}


def build_report_data(db: Session, report_type: str, days: int = 7) -> Dict[str, Any]:
    title = REPORT_TYPES.get(report_type, "CityPulse Analytical Report")
    now = utc_now()
    cutoff = now - timedelta(days=days)
    headers: List[str] = []
    rows: List[List[Any]] = []
    kpis: Dict[str, Any] = {}
    observations: List[str] = []
    recommendations: List[str] = []

    if report_type in ("traffic_congestion", "daily_operations", "weekly_performance"):
        recs = (
            db.query(TrafficObservation, GeographicLocation.name)
            .join(GeographicLocation, TrafficObservation.location_id == GeographicLocation.id)
            .filter(TrafficObservation.observed_at >= cutoff)
            .order_by(TrafficObservation.observed_at.desc())
            .limit(200)
            .all()
        )
        headers = ["Location", "Road Segment", "Speed (km/h)", "Free-Flow", "Congestion", "Delay (min)", "Condition", "Source Type", "Observed (IST)"]
        for t, name in recs:
            rows.append([
                name, t.road_segment, round(t.avg_speed_kmh, 1), round(t.free_flow_speed_kmh, 1),
                round(t.congestion_index, 1), round(t.delay_min, 1), t.condition, t.data_classification,
                to_iso_ist(t.observed_at),
            ])
        if recs:
            avg_c = sum(t.congestion_index for t, _ in recs) / len(recs)
            avg_s = sum(t.avg_speed_kmh for t, _ in recs) / len(recs)
            kpis = {
                "Avg Congestion Index": f"{avg_c:.1f}/100",
                "Avg Corridor Speed": f"{avg_s:.1f} km/h",
                "Records Analyzed": len(recs),
                "Active Alerts": db.query(UrbanAlert).filter_by(status="active").count(),
            }
            observations.append(f"Average citywide congestion across {len(recs)} observations is {avg_c:.1f}/100 with mean speed {avg_s:.1f} km/h.")
            recommendations.append("Prioritize dynamic signal timing and BEST bus priority lanes on corridors consistently exceeding 65/100 congestion.")
            if any(t.data_classification == "simulated" for t, _ in recs):
                observations.append("Note: Traffic corridor readings are currently sourced from the labelled simulation fallback (configure TOMTOM_API_KEY for live flow).")

    elif report_type in ("air_quality", "monthly_environmental"):
        recs = (
            db.query(AirQualityObservation, GeographicLocation.name)
            .join(GeographicLocation, AirQualityObservation.location_id == GeographicLocation.id)
            .filter(AirQualityObservation.observed_at >= cutoff)
            .order_by(AirQualityObservation.observed_at.desc())
            .limit(200)
            .all()
        )
        headers = ["Location", "AQI", "Standard", "CPCB Est.", "PM2.5", "PM10", "NO2", "O3", "Source Type", "Observed (IST)"]
        for a, name in recs:
            rows.append([
                name, a.aqi_value, a.aqi_standard, a.cpcb_aqi_estimate,
                a.pm2_5, a.pm10, a.no2, a.ozone, a.data_classification, to_iso_ist(a.observed_at),
            ])
        if recs:
            pm_vals = [a.pm2_5 for a, _ in recs if a.pm2_5 is not None]
            avg_pm = sum(pm_vals) / len(pm_vals) if pm_vals else 0.0
            aqi_vals = [a.aqi_value for a, _ in recs if a.aqi_value is not None]
            avg_aqi = sum(aqi_vals) / len(aqi_vals) if aqi_vals else 0.0
            kpis = {
                "Avg AQI": f"{avg_aqi:.0f}",
                "Avg PM2.5 (µg/m³)": f"{avg_pm:.1f}",
                "Peak PM2.5": f"{max(pm_vals):.1f}" if pm_vals else "N/A",
                "Records Analyzed": len(recs),
            }
            observations.append(f"Mean PM2.5 across Mumbai stations is {avg_pm:.1f} µg/m³ with average AQI {avg_aqi:.0f}.")
            recommendations.append("Issue public health advisories when PM2.5 persists above 60 µg/m³ and intensify dust-suppression measures near industrial hubs.")

    elif report_type == "public_transport":
        recs = (
            db.query(TransportObservation, TransportRoute)
            .join(TransportRoute, TransportObservation.route_id == TransportRoute.id)
            .filter(TransportObservation.observed_at >= cutoff)
            .order_by(TransportObservation.observed_at.desc())
            .limit(200)
            .all()
        )
        headers = ["Route Code", "Operator", "Mode", "Active Vehicles", "Delay (min)", "Occupancy %", "Status", "Source Type", "Observed (IST)"]
        for obs, rt in recs:
            rows.append([
                rt.route_code, rt.operator, rt.mode, obs.active_vehicles,
                obs.avg_delay_min, obs.occupancy_pct, obs.service_status, obs.data_classification, to_iso_ist(obs.observed_at),
            ])
        if recs:
            avg_d = sum(o.avg_delay_min for o, _ in recs) / len(recs)
            kpis = {
                "Routes Monitored": len(set(rt.route_code for _, rt in recs)),
                "Avg Delay (min)": f"{avg_d:.1f}",
                "Records Analyzed": len(recs),
                "Schedule Basis": "Static + Simulated Ops",
            }
            observations.append(f"Average delay across monitored BEST/Metro/Rail routes is {avg_d:.1f} minutes.")
            recommendations.append("Connect official GTFS-Realtime feeds when accessible to replace simulated operational delay metrics.")

    elif report_type == "alert_summary":
        recs = (
            db.query(UrbanAlert, GeographicLocation.name)
            .outerjoin(GeographicLocation, UrbanAlert.location_id == GeographicLocation.id)
            .order_by(UrbanAlert.detected_at.desc())
            .limit(200)
            .all()
        )
        headers = ["Alert Code", "Category", "Location", "Severity", "Status", "Metric", "Value", "Threshold", "Detected (IST)"]
        for a, name in recs:
            rows.append([
                a.alert_code, a.category, name or "Citywide", a.severity, a.status,
                a.metric_name, a.metric_value, a.threshold_value, to_iso_ist(a.detected_at),
            ])
        active_cnt = sum(1 for a, _ in recs if a.status == "active")
        kpis = {
            "Total Alerts": len(recs),
            "Active Alerts": active_cnt,
            "Acknowledged": sum(1 for a, _ in recs if a.status == "acknowledged"),
            "Resolved": sum(1 for a, _ in recs if a.status == "resolved"),
        }
        observations.append(f"{active_cnt} alert(s) currently require operator attention.")
        recommendations.append("Triage critical and high severity alerts promptly and document resolution notes for auditability.")

    return {
        "report_type": report_type,
        "title": title,
        "city": "Mumbai, Maharashtra, India",
        "period_days": days,
        "generated_at_ist": to_iso_ist(now),
        "period_start": cutoff,
        "period_end": now,
        "kpis": kpis,
        "headers": headers,
        "rows": rows,
        "observations": observations or ["Report generated from latest stored CityPulse records."],
        "recommendations": recommendations or ["Continue monitoring live API ingestion health via Data Sources module."],
    }


def export_report(db: Session, report_type: str, fmt: str = "csv", days: int = 7) -> Tuple[bytes, str, str]:
    data = build_report_data(db, report_type, days)
    stamp = utc_now().strftime("%Y%m%d_%H%M%S")
    base_name = f"citypulse_{report_type}_{stamp}"

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([f"CityPulse – {data['title']} ({data['city']})"])
        writer.writerow([f"Generated: {data['generated_at_ist']}", f"Period: Last {days} day(s)"])
        writer.writerow([])
        writer.writerow(data["headers"])
        writer.writerows(data["rows"])
        content = buf.getvalue().encode("utf-8")
        file_name = f"{base_name}.csv"
        media_type = "text/csv"

    elif fmt == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "MIS Report"
        header_fill = PatternFill(start_color="17242B", end_color="17242B", fill_type="solid")
        sub_fill = PatternFill(start_color="398F88", end_color="398F88", fill_type="solid")
        white_bold = Font(color="FFFFFF", bold=True)

        ws.append([f"CityPulse – {data['title']}"])
        ws["A1"].font = Font(size=14, bold=True, color="17242B")
        ws.append([f"City: {data['city']} | Generated: {data['generated_at_ist']} | Period: Last {days} day(s)"])
        ws.append([])

        ws.append(["KEY PERFORMANCE INDICATORS"])
        ws["A4"].fill = sub_fill
        ws["A4"].font = white_bold
        for k, v in data["kpis"].items():
            ws.append([k, v])
        ws.append([])

        hdr_row = ws.max_row + 1
        ws.append(data["headers"])
        for col_idx in range(1, len(data["headers"]) + 1):
            cell = ws.cell(row=hdr_row, column=col_idx)
            cell.fill = header_fill
            cell.font = white_bold
            cell.alignment = Alignment(horizontal="center")

        for r in data["rows"]:
            ws.append(r)

        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 3, 12), 36)

        bio = io.BytesIO()
        wb.save(bio)
        content = bio.getvalue()
        file_name = f"{base_name}.xlsx"
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    elif fmt == "pdf":
        bio = io.BytesIO()
        doc = SimpleDocTemplate(bio, pagesize=landscape(A4), topMargin=28, bottomMargin=28, leftMargin=28, rightMargin=28)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("CPTitle", parent=styles["Heading1"], textColor=colors.HexColor("#17242B"), fontSize=16)
        meta_style = ParagraphStyle("CPMeta", parent=styles["Normal"], textColor=colors.HexColor("#344D5A"), fontSize=9)
        elements = [
            Paragraph(f"CityPulse – {data['title']}", title_style),
            Paragraph(f"{data['city']} | Generated: {data['generated_at_ist']} | Period: Last {days} day(s)", meta_style),
            Spacer(1, 12),
        ]

        if data["kpis"]:
            kpi_data = [list(data["kpis"].keys()), [str(v) for v in data["kpis"].values()]]
            kt = Table(kpi_data)
            kt.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#398F88")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#EDF1EF")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#A5C8BB")),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]))
            elements.append(kt)
            elements.append(Spacer(1, 12))

        table_rows = [data["headers"]] + [[str(x) if x is not None else "" for x in r] for r in data["rows"][:45]]
        t = Table(table_rows, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17242B")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EDF1EF")]),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5D1")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 12))
        elements.append(Paragraph("<b>Key Observations:</b> " + " ".join(data["observations"]), meta_style))
        elements.append(Paragraph("<b>Recommendations:</b> " + " ".join(data["recommendations"]), meta_style))
        doc.build(elements)
        content = bio.getvalue()
        file_name = f"{base_name}.pdf"
        media_type = "application/pdf"
    else:
        import json
        content = json.dumps(data, default=str, indent=2).encode("utf-8")
        file_name = f"{base_name}.json"
        media_type = "application/json"

    db.add(ReportHistory(
        report_type=report_type,
        title=data["title"],
        format=fmt,
        period_start=data["period_start"],
        period_end=data["period_end"],
        file_name=file_name,
        row_count=len(data["rows"]),
    ))
    db.commit()
    return content, file_name, media_type
