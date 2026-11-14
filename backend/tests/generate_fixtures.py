import os
from pathlib import Path
import docx
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

FIXTURES_DIR = Path(__file__).parent / "fixtures"
FIXTURES_DIR.mkdir(parents=True, exist_ok=True)


def generate_pdf():
    pdf_path = FIXTURES_DIR / "admissions_guide.pdf"
    doc = SimpleDocTemplate(str(pdf_path), pagesize=letter)
    styles = getSampleStyleSheet()
    story = []

    # Title & Introduction
    title_style = styles["Heading1"]
    story.append(Paragraph("College Admissions and Fee Policy 2026-2027", title_style))
    story.append(Spacer(1, 12))
    
    body_style = styles["Normal"]
    story.append(Paragraph(
        "Welcome to the College of Engineering & Technology. All candidates seeking admission to undergraduate programs "
        "must hold at least 60% aggregate marks in mathematics, physics, and chemistry.",
        body_style
    ))
    story.append(Spacer(1, 16))

    # Fee Table
    story.append(Paragraph("Undergraduate Program Fee Structure", styles["Heading2"]))
    story.append(Spacer(1, 8))

    table_data = [
        ["Program", "Category", "Tuition Fee", "Security Deposit", "Annual Total"],
        ["B.Tech Computer Science", "General", "$4,500", "$500", "$5,000"],
        ["B.Tech Mechanical", "General", "$4,200", "$500", "$4,700"],
        ["B.Tech Electrical", "General", "$4,200", "$500", "$4,700"],
        ["B.Sc Data Science", "General", "$3,800", "$400", "$4,200"]
    ]
    t = Table(table_data)
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.navy),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0,0), (-1,0), 6),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
    ]))
    story.append(t)
    story.append(Spacer(1, 16))

    story.append(Paragraph("Scholarship Criteria", styles["Heading2"]))
    story.append(Paragraph(
        "Students scoring above 95% in qualifying examinations are eligible for a 50% waiver on tuition fees. "
        "Applications must be submitted to the Dean's office before August 15.",
        body_style
    ))

    doc.build(story)
    print(f"[+] Generated PDF: {pdf_path}")


def generate_docx():
    docx_path = FIXTURES_DIR / "tuition_fees.docx"
    doc = docx.Document()
    doc.add_heading("Hostel Accommodation and Meal Plan Rules", level=1)
    doc.add_paragraph("The college provides separate hostel facilities for male and female undergraduate students.")
    
    doc.add_heading("Fee Breakdown per Semester", level=2)
    tbl = doc.add_table(rows=4, cols=3)
    data = [
        ["Room Type", "Occupancy", "Fee per Semester"],
        ["Single AC", "Single", "$1,800"],
        ["Double Non-AC", "Double", "$1,200"],
        ["Triple Sharing", "Triple", "$900"]
    ]
    for r_idx, row in enumerate(data):
        for c_idx, val in enumerate(row):
            tbl.cell(r_idx, c_idx).text = val

    doc.add_heading("Curfew and Code of Conduct", level=2)
    doc.add_paragraph("All residents must swipe their campus cards before 10:00 PM. Visitors are prohibited after 8:00 PM.")
    doc.save(str(docx_path))
    print(f"[+] Generated DOCX: {docx_path}")


def generate_markdown():
    md_path = FIXTURES_DIR / "academic_calendar.md"
    content = """# Academic Calendar & Examination Timetable 2026-2027

## Fall Semester Milestones

The fall semester begins on August 20, 2026. Students must register for courses prior to August 18.

| Milestone Event | Date | Responsible Office |
|---|---|---|
| Course Registration Deadline | August 18, 2026 | Registrar Office |
| Classes Commencement | August 20, 2026 | Academic Affairs |
| Mid-Term Examinations | October 12-19, 2026 | Controller of Examinations |
| Last Day of Instruction | December 04, 2026 | Academic Affairs |
| Final Semester Examinations | December 10-22, 2026 | Controller of Examinations |

## Grading Policy
Grades are released within 14 calendar days after the conclusion of final examinations. Re-evaluation requests must be filed within 7 days of result publication with a $25 processing fee.
"""
    md_path.write_text(content, encoding="utf-8")
    print(f"[+] Generated Markdown: {md_path}")


def generate_txt():
    txt_path = FIXTURES_DIR / "campus_facilities.txt"
    content = """College Campus Facilities and Library Guidelines

The central library is open Monday through Saturday from 8:00 AM to 11:00 PM.
Students may borrow up to 5 books simultaneously for a duration of 21 days.
Late returns incur a fee of $0.50 per book per day.

The campus medical center provides 24/7 emergency response, general medicine consultations, and pharmacy services.
Emergency Contact Hotline: +1-555-019-2834.
"""
    txt_path.write_text(content, encoding="utf-8")
    print(f"[+] Generated TXT: {txt_path}")


def generate_html():
    html_path = FIXTURES_DIR / "college_portal.html"
    content = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>College Degree Programs & Placement Records</title>
</head>
<body>
    <header>
        <h1>Department of Computer Science & Engineering</h1>
    </header>
    <main>
        <p>The CSE department is accredited by ABET and offers comprehensive research opportunities in AI, Systems, and Cybersecurity.</p>
        
        <h2>2026 Placement Statistics</h2>
        <table>
            <thead>
                <tr>
                    <th>Metric</th>
                    <th>Statistics</th>
                </tr>
            </thead>
            <tbody>
                <tr>
                    <td>Placement Rate</td>
                    <td>96.8%</td>
                </tr>
                <tr>
                    <td>Average Starting Salary</td>
                    <td>$88,500</td>
                </tr>
                <tr>
                    <td>Highest Package</td>
                    <td>$165,000</td>
                </tr>
                <tr>
                    <td>Top Recruiters</td>
                    <td>Google, Microsoft, Amazon, Cisco</td>
                </tr>
            </tbody>
        </table>
    </main>
</body>
</html>
"""
    html_path.write_text(content, encoding="utf-8")
    print(f"[+] Generated HTML: {html_path}")


def generate_edge_cases():
    # Empty file
    empty_path = FIXTURES_DIR / "empty_file.pdf"
    empty_path.write_bytes(b"")
    
    # Unsupported file
    unsupported_path = FIXTURES_DIR / "unsupported.xyz"
    unsupported_path.write_text("Binary or unknown format", encoding="utf-8")
    print(f"[+] Generated edge cases (empty and unsupported files)")


if __name__ == "__main__":
    generate_pdf()
    generate_docx()
    generate_markdown()
    generate_txt()
    generate_html()
    generate_edge_cases()
    print("[SUCCESS] All test fixtures created!")
