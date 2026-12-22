import argparse
import csv
import io
import json
import mimetypes
import re
import sqlite3
import sys
import threading
import webbrowser
from contextlib import closing
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit


SOURCE_DIRECTORY = Path(__file__).resolve().parent
BUNDLE_DIRECTORY = Path(getattr(sys, "_MEIPASS", SOURCE_DIRECTORY))
WEB_DIRECTORY = BUNDLE_DIRECTORY / "web"
DATABASE_PATH = Path(
    r"C:\26KG2365-X45C7-4CEF-G3FA-AWQ44R7YE325\W_A_E_C_D_a_t_a_b_a_s_e.cnt"
)
NO_REGISTRATION_MESSAGE = (
    "WAEC 2026 student data was not found on this PC. This means no students "
    "have been registered on this computer for the WAEC 2026 examination."
)

mimetypes.add_type("application/manifest+json", ".webmanifest")


def connect_database(database_path):
    database_uri = database_path.resolve().as_uri() + "?mode=ro"
    connection = sqlite3.connect(database_uri, uri=True, timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    return connection


def fetch_centres(database_path):
    with closing(connect_database(database_path)) as connection:
        rows = connection.execute("""
            SELECT e.CentreCode, COALESCE(MAX(c.Centre), '') AS CentreName
            FROM Entries AS e
            LEFT JOIN Centres AS c ON c.CentreCode = e.CentreCode
            WHERE e.CentreCode IS NOT NULL
              AND TRIM(CAST(e.CentreCode AS TEXT)) <> ''
            GROUP BY e.CentreCode
            ORDER BY e.CentreCode COLLATE NOCASE
        """).fetchall()
    return [
        {"code": row["CentreCode"], "name": row["CentreName"]}
        for row in rows
    ]


def fetch_entries(database_path, centre_code, search_name=""):
    search_value = search_name.strip().casefold()
    if len(search_value) > 200:
        raise ValueError("Name search must be 200 characters or fewer.")

    with closing(connect_database(database_path)) as connection:
        rows = connection.execute("""
            SELECT e.CentreCode, e.CandID, e.CASSRefNo, e.NIN,
                   e.Surname, e.FirstName, e.OtherName, e.DateOfBirth,
                   e.Sex, e.Disability, e.UseBraille, e.GSMNo,
                   COALESCE(length(e.Image), 0) AS ImageSize
            FROM Entries AS e
            WHERE e.CentreCode = ?
            ORDER BY e.Surname COLLATE NOCASE, e.FirstName COLLATE NOCASE,
                     e.OtherName COLLATE NOCASE, e.CandID
        """, (centre_code,)).fetchall()

    records = []
    for row in rows:
        name_parts = [
            str(value).strip()
            for value in (row["Surname"], row["FirstName"], row["OtherName"])
            if value and str(value).strip()
        ]
        name = " ".join(name_parts)
        if search_value and not any(
            search_value in str(value or "").casefold()
            for value in (row["Surname"], row["FirstName"], row["OtherName"])
        ):
            continue

        passport_query = urlencode({
            "centre": row["CentreCode"],
            "candidate": row["CandID"],
        })
        sex_value = str(row["Sex"])
        records.append({
            "centre_code": row["CentreCode"],
            "candidate_id": row["CandID"],
            "cass_reference": row["CASSRefNo"],
            "nin": row["NIN"],
            "name": name,
            "date_of_birth": row["DateOfBirth"],
            "sex": {"1": "Male", "2": "Female"}.get(sex_value, sex_value),
            "disability": row["Disability"],
            "use_braille": bool(row["UseBraille"]),
            "phone": row["GSMNo"] or "",
            "image_size": row["ImageSize"],
            "passport_url": f"/api/passport?{passport_query}",
        })
    return records


def fetch_passport(database_path, centre_code, candidate_id):
    try:
        candidate_id = int(candidate_id)
    except ValueError as exc:
        raise ValueError("Candidate ID must be an integer.") from exc

    with closing(connect_database(database_path)) as connection:
        row = connection.execute("""
            SELECT Image
            FROM Entries
            WHERE CentreCode = ? AND CandID = ?
        """, (centre_code, candidate_id)).fetchone()
    if row is None or not row["Image"]:
        raise LookupError("Passport image not found.")
    return row["Image"]


def image_content_type(image_data):
    if image_data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if image_data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if image_data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if image_data.startswith(b"BM"):
        return "image/bmp"
    if image_data.startswith(b"RIFF") and image_data[8:12] == b"WEBP":
        return "image/webp"
    return "application/octet-stream"


def export_txt(records):
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter="\t", lineterminator="\n")
    writer.writerow(("CentreNo", "Names", "DOB", "NIN", "Phone"))
    for record in records:
        writer.writerow((
            record["centre_code"],
            record["name"],
            record["date_of_birth"] or "",
            record["nin"] or "",
            record["phone"],
        ))
    return output.getvalue().encode("utf-8")


def export_pdf(records, centre_code, centre_name):
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
        from xml.sax.saxutils import escape
    except ImportError as exc:
        raise RuntimeError(
            "PDF export requires ReportLab. Install it with "
            "'python -m pip install reportlab'."
        ) from exc

    if not records:
        raise LookupError("No candidates match the selected CentreNo and name filter.")

    buffer = io.BytesIO()
    page_width, _ = landscape(A4)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "StudentListTitle",
        parent=styles["Title"],
        alignment=1,
        fontSize=15,
    )
    cell_style = ParagraphStyle(
        "StudentListCell",
        parent=styles["BodyText"],
        fontSize=7,
        leading=9,
    )
    header_style = ParagraphStyle(
        "StudentListHeader",
        parent=cell_style,
        textColor=colors.white,
    )
    headings = (
        "Candidate ID", "CASS Reference", "Name", "Date of Birth",
        "Sex", "NIN", "Phone",
    )
    table_data = [[Paragraph(escape(value), header_style) for value in headings]]
    for record in records:
        values = (
            record["candidate_id"],
            record["cass_reference"],
            record["name"],
            record["date_of_birth"],
            record["sex"],
            record["nin"],
            record["phone"],
        )
        table_data.append([
            Paragraph(escape(str(value or "")), cell_style)
            for value in values
        ])

    base_widths = [58, 105, 195, 86, 45, 115, 90]
    available_width = page_width - 24 * mm
    scale = available_width / sum(base_widths)
    table = Table(
        table_data,
        colWidths=[width * scale for width in base_widths],
        repeatRows=1,
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1d4ed8")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white, colors.HexColor("#eff6ff"),
        ]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))

    title = f"Student List - CentreNo {centre_code}"
    if centre_name:
        title += f" - {centre_name}"
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title=title,
    )
    document.build([
        Paragraph(escape(title), title_style),
        Spacer(1, 5 * mm),
        table,
    ])
    return buffer.getvalue()


def safe_filename(value):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", str(value)).strip("_") or "centre"


def make_handler(database_path):
    class VeriFormHandler(SimpleHTTPRequestHandler):
        server_version = "VeriFormLocal/1.0"
        sys_version = ""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(WEB_DIRECTORY), **kwargs)

        def end_headers(self):
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data:; style-src 'self'; "
                "script-src 'self'; connect-src 'self'; manifest-src 'self'; "
                "object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
            )
            super().end_headers()

        def log_message(self, format_string, *args):
            request_path = urlsplit(self.path).path
            print(
                f"{self.address_string()} {request_path} "
                f"{format_string % args}",
                file=sys.stderr,
            )

        def send_json(self, status_code, payload):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def send_download(self, content, content_type, filename):
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header(
                "Content-Disposition", f'attachment; filename="{filename}"'
            )
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def query_value(self, query, name):
            return parse_qs(query, keep_blank_values=True).get(name, [""])[0]

        def do_GET(self):
            host = self.headers.get("Host", "").split(":", 1)[0].strip("[]").lower()
            if self.client_address[0] not in {"127.0.0.1", "::1"} or host not in {
                "127.0.0.1",
                "localhost",
            }:
                self.send_error(403, "VeriForm is available only on this computer.")
                return

            request = urlsplit(self.path)
            if request.path.startswith("/api/") and not database_path.is_file():
                self.send_json(404, {"error": NO_REGISTRATION_MESSAGE})
                return

            try:
                if request.path == "/api/centres":
                    self.send_json(200, {"centres": fetch_centres(database_path)})
                elif request.path == "/api/entries":
                    self.serve_entries(request.query)
                elif request.path == "/api/passport":
                    self.serve_passport(request.query)
                elif request.path == "/api/export/txt":
                    self.serve_txt_export(request.query)
                elif request.path == "/api/export/pdf":
                    self.serve_pdf_export(request.query)
                elif request.path.startswith("/api/"):
                    self.send_json(404, {"error": "API route not found."})
                else:
                    super().do_GET()
            except ValueError as exc:
                self.send_json(400, {"error": str(exc)})
            except LookupError as exc:
                self.send_json(404, {"error": str(exc)})
            except sqlite3.Error as exc:
                self.send_json(500, {"error": f"Database request failed: {exc}"})
            except OSError as exc:
                self.send_json(500, {"error": f"Request failed: {exc}"})

        def selected_centre_and_search(self, query):
            centre_code = self.query_value(query, "centre").strip()
            if not centre_code:
                raise ValueError("Select a CentreNo first.")
            search_name = self.query_value(query, "q")
            return centre_code, search_name

        def serve_entries(self, query):
            centre_code, search_name = self.selected_centre_and_search(query)
            records = fetch_entries(database_path, centre_code, search_name)
            self.send_json(200, {
                "centre_code": centre_code,
                "search_name": search_name,
                "records": records,
            })

        def serve_passport(self, query):
            parameters = parse_qs(query, keep_blank_values=True)
            centre_code = parameters.get("centre", [""])[0].strip()
            candidate_id = parameters.get("candidate", [""])[0]
            if not centre_code or not candidate_id:
                raise ValueError("CentreNo and Candidate ID are required.")
            image_data = fetch_passport(database_path, centre_code, candidate_id)
            self.send_response(200)
            self.send_header("Content-Type", image_content_type(image_data))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(image_data)))
            self.end_headers()
            self.wfile.write(image_data)

        def serve_txt_export(self, query):
            centre_code, search_name = self.selected_centre_and_search(query)
            records = fetch_entries(database_path, centre_code, search_name)
            if not records:
                raise LookupError("No candidates match the selected CentreNo and name filter.")
            filename = f"Students_{safe_filename(centre_code)}.txt"
            self.send_download(
                export_txt(records),
                "text/plain; charset=utf-8",
                filename,
            )

        def serve_pdf_export(self, query):
            centre_code, search_name = self.selected_centre_and_search(query)
            records = fetch_entries(database_path, centre_code, search_name)
            with closing(connect_database(database_path)) as connection:
                centre = connection.execute(
                    "SELECT Centre FROM Centres WHERE CentreCode = ?",
                    (centre_code,),
                ).fetchone()
            centre_name = centre["Centre"] if centre else ""
            try:
                content = export_pdf(records, centre_code, centre_name)
            except RuntimeError as exc:
                self.send_json(503, {"error": str(exc)})
                return
            filename = f"Students_{safe_filename(centre_code)}.pdf"
            self.send_download(content, "application/pdf", filename)

    return VeriFormHandler


def parse_port(value):
    try:
        port = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Port must be an integer.") from exc
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("Port must be between 1 and 65535.")
    return port


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run the local VeriForm browser app for viewing student entries."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DATABASE_PATH,
        help="SQLite database path (defaults to the fixed Windows database location).",
    )
    parser.add_argument("--port", type=parse_port, default=8765)
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Start the local server without opening a browser tab.",
    )
    args = parser.parse_args(argv)

    if not WEB_DIRECTORY.is_dir():
        parser.error(f"Web assets folder not found: {WEB_DIRECTORY}")

    if args.db.is_file():
        try:
            with closing(connect_database(args.db)) as connection:
                connection.execute("SELECT CentreCode FROM Entries LIMIT 0")
        except sqlite3.Error as exc:
            parser.error(f"Could not open Entries database: {exc}")
    else:
        print(NO_REGISTRATION_MESSAGE, file=sys.stderr)

    server = ThreadingHTTPServer(
        ("127.0.0.1", args.port),
        make_handler(args.db.resolve()),
    )
    server.daemon_threads = True
    address = f"http://127.0.0.1:{server.server_port}/"
    print(f"VeriForm browser app is available at {address}")
    print("This server is limited to this computer. Press Ctrl+C to stop.")
    if not args.no_browser:
        threading.Timer(0.7, webbrowser.open, args=(address,)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping VeriForm browser app.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
