"""Build the formatted report (and poster PDF) from their sources.

    py tools/build_docs.py

reports/performance_report.md  -> reports/performance_report.html + .pdf
poster/arcade_day_poster.html  -> poster/arcade_day_poster.pdf

Needs the `markdown` package (pip install markdown) and Microsoft Edge or
Google Chrome for the PDF step (headless "print to PDF"). If no browser is
found the HTML is still written; open it and print to PDF by hand.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent

REPORT_CSS = """
@page { size: A4; margin: 15mm 16mm; }
body { font: 9.6pt/1.36 "Segoe UI", Helvetica, Arial, sans-serif; color: #1a1a1a;
       max-width: 178mm; margin: 0 auto; }
h1 { font-size: 17pt; margin: 0 0 2pt; color: #92400e; }
h2 { font-size: 12pt; margin: 12pt 0 4pt; border-bottom: 1.5px solid #f59e0b;
     padding-bottom: 1pt; break-after: avoid; }
h3 { font-size: 10.5pt; margin: 9pt 0 3pt; break-after: avoid; }
p { margin: 4pt 0; }
ul { margin: 3pt 0; padding-left: 16pt; }
li { margin: 1pt 0; }
table { border-collapse: collapse; margin: 5pt 0; font-size: 8.8pt; break-inside: avoid; }
th, td { border-bottom: 1px solid #ddd; padding: 2pt 6pt; text-align: right; }
th:first-child, td:first-child { text-align: left; }
th { background: #fff7e6; border-bottom: 1.5px solid #d97706; }
img { max-width: 100%; display: block; margin: 5pt auto; break-inside: avoid; }
img.half { max-width: 50%; }
.figures { break-before: page; }
.figures img { margin: 1pt auto; max-height: 54mm; }
.figures p { text-align: center; margin: 0 0 5pt; font-size: 8.8pt; }
code { font: 8.8pt Consolas, monospace; background: #f5f5f4; padding: 0 2px; border-radius: 2px; }
"""


def find_browser():
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for name in ("msedge", "google-chrome", "chromium", "chrome"):
        if shutil.which(name):
            return shutil.which(name)
    return next((c for c in candidates if Path(c).exists()), None)


def print_pdf(browser, html_path, pdf_path):
    subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()],
                   check=True, capture_output=True, timeout=120)
    print(f"wrote {pdf_path.relative_to(ROOT)}")


def build_report():
    src = ROOT / "reports" / "performance_report.md"
    body = markdown.markdown(src.read_text(encoding="utf-8"), extensions=["tables", "md_in_html"])
    html = ("<!doctype html><html><head><meta charset='utf-8'>"
            "<title>CHIP-8 Performance Analysis</title>"
            f"<style>{REPORT_CSS}</style></head><body>{body}</body></html>")
    out = src.with_suffix(".html")
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)}")
    return out


def main():
    browser = find_browser()
    targets = [build_report()]
    poster = ROOT / "poster" / "arcade_day_poster.html"
    if poster.exists():
        targets.append(poster)
    if browser is None:
        print("no Edge/Chrome found: open the HTML files and print them to PDF")
        return 1
    for html in targets:
        print_pdf(browser, html, html.with_suffix(".pdf"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
