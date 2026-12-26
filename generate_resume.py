from fpdf import FPDF
import os

pdf = FPDF()
pdf.add_page()
pdf.set_font("Arial", size=15)
pdf.cell(200, 10, txt="John Doe - Software Engineer", ln=1, align='C')
pdf.set_font("Arial", size=12)
pdf.cell(200, 10, txt="Email: john.doe@example.com | Phone: 555-1234", ln=1, align='C')
pdf.ln(10)

pdf.set_font("Arial", 'B', size=14)
pdf.cell(200, 10, txt="Experience", ln=1)
pdf.set_font("Arial", size=12)
pdf.multi_cell(0, 10, txt="- Software Developer at TechCorp (2020-Present)\n  Developed Python backend services and managed PostgreSQL databases.\n- Junior Web Developer at WebSolutions (2018-2020)\n  Built React frontends and integrated REST APIs.")
pdf.ln(5)

pdf.set_font("Arial", 'B', size=14)
pdf.cell(200, 10, txt="Education", ln=1)
pdf.set_font("Arial", size=12)
pdf.multi_cell(0, 10, txt="B.S. in Computer Science - State University (2014-2018)")
pdf.ln(5)

pdf.set_font("Arial", 'B', size=14)
pdf.cell(200, 10, txt="Skills", ln=1)
pdf.set_font("Arial", size=12)
pdf.multi_cell(0, 10, txt="Python, JavaScript, React, SQL, Git, Basic Docker")

pdf_file = "mock_resume.pdf"
pdf.output(pdf_file)
print(f"Created {os.path.abspath(pdf_file)}")
