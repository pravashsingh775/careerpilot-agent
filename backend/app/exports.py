import csv
import io
import json

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas


EXPORT_FIELDS = [
    "company",
    "title",
    "job_type",
    "mode",
    "location",
    "fit_score",
    "eligibility_status",
    "verification_status",
    "official_url",
    "deadline",
    "salary",
    "application_status",
]


def _safe_cell(value: object) -> object:
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{value}"
    return value


def export_csv(jobs: list[dict]) -> bytes:
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=EXPORT_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for job in jobs:
        writer.writerow({field: _safe_cell(job.get(field, "")) for field in EXPORT_FIELDS})
    return output.getvalue().encode("utf-8")


def export_json(jobs: list[dict], profile: dict) -> bytes:
    return json.dumps({"candidate_profile": profile, "opportunities": jobs}, indent=2).encode("utf-8")


def export_xlsx(jobs: list[dict]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Opportunities"
    sheet.append([field.replace("_", " ").title() for field in EXPORT_FIELDS])
    header_fill = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    for cell in sheet[1]:
        cell.fill = header_fill
        cell.font = header_font

    for job in jobs:
        sheet.append([_safe_cell(job.get(field, "")) for field in EXPORT_FIELDS])

    for col in sheet.columns:
        max_len = max((len(str(cell.value or "")) for cell in col), default=12)
        sheet.column_dimensions[col[0].column_letter].width = min(max(max_len + 3, 12), 45)

    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def export_pdf(jobs: list[dict], profile: dict) -> bytes:
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4)
    width, height = A4
    margin_x = 40
    max_width = width - 2 * margin_x

    def draw_header() -> float:
        pdf.setFont("Helvetica-Bold", 15)
        pdf.drawString(margin_x, height - 45, "Career Scout AI - Opportunity Report")
        pdf.setFont("Helvetica", 9)
        pdf.drawString(
            margin_x,
            height - 64,
            f"Candidate: {profile.get('name') or 'Not provided'} | Education: {profile.get('education', '')} | Location: {profile.get('location', '')}"[:110],
        )
        pdf.line(margin_x, height - 72, width - margin_x, height - 72)
        return height - 92

    y = draw_header()
    if not jobs:
        pdf.setFont("Helvetica", 10)
        pdf.drawString(margin_x, y, "No opportunities matched the export criteria.")
    else:
        for idx, job in enumerate(jobs[:60], start=1):
            sample_tag = " [SAMPLE]" if job.get("sample") else ""
            headline = f"{idx}. {job.get('title', '')} — {job.get('company', '')}{sample_tag}"
            meta = (
                f"Fit: {job.get('fit_score', 0)}% | {job.get('job_type', '')} | {job.get('mode', '')} | "
                f"{job.get('location', '')} | {job.get('verification_status', '')} | {job.get('application_status', '')}"
            )
            url_line = f"URL: {job.get('official_url', 'N/A')}"
            reason_lines = simpleSplit(f"Match: {job.get('match_reason', '')}", "Helvetica", 8.5, max_width)

            needed_height = 42 + len(reason_lines) * 11
            if y - needed_height < 45:
                pdf.showPage()
                y = draw_header()

            pdf.setFont("Helvetica-Bold", 10)
            for line in simpleSplit(headline, "Helvetica-Bold", 10, max_width):
                pdf.drawString(margin_x, y, line)
                y -= 13

            pdf.setFont("Helvetica", 8.5)
            for line in simpleSplit(meta, "Helvetica", 8.5, max_width):
                pdf.drawString(margin_x, y, line)
                y -= 11

            for line in reason_lines[:2]:
                pdf.drawString(margin_x, y, line)
                y -= 11

            pdf.drawString(margin_x, y, url_line[:110])
            y -= 16

    pdf.save()
    return output.getvalue()
