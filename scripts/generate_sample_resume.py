"""
One-off script to generate samples/resume.pdf — a realistic but fake
resume used to exercise the PDF parser during development and as the
sample input referenced in the README.

This is a dev utility, not part of the pipeline itself.
"""
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

OUTPUT_PATH = "samples/resume.pdf"

LINES = [
    ("Priya Sharma", 13, True),
    ("Senior Backend Engineer", 10, False),
    ("priya.sharma@example.com  |  +1 415 555 0182  |  linkedin.com/in/priyasharma", 9, False),
    ("github.com/priyasharma-dev", 9, False),
    ("", 9, False),
    ("Experience", 11, True),
    ("Backend Engineer, Nimbus Analytics — Jan 2022 to Present", 9, False),
    ("Built and maintained the candidate matching service handling 2M+ requests/day.", 9, False),
    ("", 9, False),
    ("Software Engineer, Brightline Systems — Jun 2019 to Dec 2021", 9, False),
    ("Owned the payments reconciliation pipeline across three regions.", 9, False),
    ("", 9, False),
    ("Education", 11, True),
    ("B.Tech in Computer Science, Indian Institute of Technology, Bombay — 2019", 9, False),
    ("", 9, False),
    ("Skills", 11, True),
    ("Python, JS, Node.js, PostgreSQL, AWS, Docker, ML, React.js", 9, False),
]


def generate(path: str = OUTPUT_PATH) -> None:
    c = canvas.Canvas(path, pagesize=letter)
    width, height = letter
    y = height - 60

    for text, size, bold in LINES:
        if text:
            c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
            c.drawString(60, y, text)
        y -= size + 8

    c.save()
    print(f"Sample resume written to {path}")


if __name__ == "__main__":
    generate()
