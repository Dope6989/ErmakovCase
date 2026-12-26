"""Offline tests for the LMS client.

Starts a local mock HTTP server that imitates the Moodle REST endpoint and the
Open edX course-list endpoint, then runs Main against it and checks the output.
Run:  python run_tests.py
"""

import http.server
import json
import os
import pathlib
import socket
import subprocess
import sys
import threading
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
CLIENT = HERE.parent / "lms_client"
EVIDENCE = HERE.parent / "test_evidence.txt"
JAVA = os.environ.get("JAVA_EXE", r"C:\Users\Grisaia\.jdks\axiomjdk-27\bin\java.exe")

MOODLE_COURSES = [
    {"id": 1, "category": 0, "fullname": "MY-LMS", "shortname": "site"},
    {"id": 2, "category": 1, "shortname": "COURSE1",
     "fullname": "Программирование — COURSE1"},
]
OPENEDX_COURSES = {
    "results": [
        {"id": "course-v1:RNT+CS101+2026", "name": "Основы программирования"},
        {"id": "course-v1:RNT+LMS202+2026", "name": "Учебная платформа"},
    ],
    "pagination": {"count": 2, "num_pages": 1, "next": None, "previous": None},
}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, text):
        data = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def reply_json(self, obj, ensure_ascii=True):
        self.reply(200, json.dumps(obj, ensure_ascii=ensure_ascii))

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path.startswith("/forbidden/"):
            self.reply(403, '{"detail":"forbidden"}')
            return
        if path.startswith("/servererror/"):
            self.reply(500, '{"detail":"server error"}')
            return

        if path.endswith("/webservice/rest/server.php"):
            token = query.get("wstoken", [""])[0]
            function = query.get("wsfunction", [""])[0]
            fmt = query.get("moodlewsrestformat", [""])[0]
            if fmt != "json" or function != "core_course_get_courses":
                self.reply_json({"exception": "moodle_exception",
                                 "errorcode": "invalidfunction",
                                 "message": "Invalid function"})
                return
            if token in ("goodtoken", "good token+"):
                self.reply_json(MOODLE_COURSES)
            elif token == "servicetoken":
                self.reply_json({"exception": "moodle_exception",
                                 "errorcode": "accessexception",
                                 "message": "Access control exception"})
            else:
                self.reply_json({"exception": "moodle_exception",
                                 "errorcode": "invalidtoken",
                                 "message": "Invalid token - token not found"})
            return

        if path.endswith("/api/courses/v1/courses/"):
            self.reply_json(OPENEDX_COURSES, ensure_ascii=False)
            return

        self.reply(404, '{"detail":"not found"}')


def free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def run_main(moodle_url, token, openedx_url):
    command = [JAVA, "-Dstdout.encoding=UTF-8", "-Dstderr.encoding=UTF-8",
               "-cp", "build", "Main", moodle_url, token, openedx_url]
    result = subprocess.run(command, cwd=CLIENT, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=90)
    return result


def main():
    port = free_port()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    mock = "http://127.0.0.1:%d" % port
    stopped = "http://127.0.0.1:%d" % free_port()
    print("mock server:", mock, "| stopped address:", stopped)

    expected_ok = (
        "Moodle: OK, courses 2\n"
        "  - MY-LMS\n"
        "  - Программирование — COURSE1\n"
        "Open edX: OK, courses 2\n"
        "  - Основы программирования\n"
        "  - Учебная платформа\n"
    )
    cases = [
        ("success: both platforms", mock, "goodtoken", mock, expected_ok),
        ("invalid Moodle token", mock, "badtoken", mock,
         "Moodle: FAILED, invalid token\n" + expected_ok.split("\n", 3)[3]),
        ("Moodle stopped", stopped, "goodtoken", mock,
         "Moodle: FAILED, no connection\n" + expected_ok.split("\n", 3)[3]),
        ("Open edX stopped", mock, "goodtoken", stopped,
         expected_ok.split("Open edX:", 1)[0] + "Open edX: FAILED, no connection\n"),
        ("both stopped", stopped, "goodtoken", stopped,
         "Moodle: FAILED, no connection\nOpen edX: FAILED, no connection\n"),
        ("Moodle service error", mock, "servicetoken", mock,
         "Moodle: FAILED, error: accessexception\n" + expected_ok.split("\n", 3)[3]),
        ("Moodle HTTP 500", mock + "/servererror", "goodtoken", mock,
         "Moodle: FAILED, HTTP 500\n" + expected_ok.split("\n", 3)[3]),
        ("Open edX HTTP 403", mock, "goodtoken", mock + "/forbidden",
         expected_ok.split("Open edX:", 1)[0] + "Open edX: FAILED, HTTP 403\n"),
        ("trailing slashes and URL-encoded token", mock + "/", "good token+",
         mock + "///", expected_ok),
        ("bad URL", "not a url", "goodtoken", "not a url",
         "Moodle: FAILED, bad URL\nOpen edX: FAILED, bad URL\n"),
    ]

    lines = ["Offline verification of the Java LMS client (not a live Moodle/Open edX run)",
             "Mock server: " + mock, "Stopped address: " + stopped, ""]
    failed = 0
    for name, moodle_url, token, openedx_url, expected in cases:
        result = run_main(moodle_url, token, openedx_url)
        ok = (result.returncode == 0 and result.stdout == expected)
        if not ok:
            failed += 1
        printed_token = token if token in ("goodtoken", "badtoken", "servicetoken") else "good token+"
        lines.append("=== %s ===" % name)
        lines.append("command: java Main %s %s %s" % (moodle_url, printed_token, openedx_url))
        lines.append("exit: %d" % result.returncode)
        lines.append("stdout:")
        lines.append(result.stdout.rstrip("\n"))
        if result.stderr.strip():
            lines.append("stderr:")
            lines.append(result.stderr.rstrip("\n"))
        lines.append("RESULT: %s" % ("PASS" if ok else "FAIL"))
        lines.append("")
        print("%-45s %s (exit %d)" % (name, "PASS" if ok else "FAIL", result.returncode))
        if not ok:
            print("--- expected ---\n" + expected + "--- got ---\n" + result.stdout)
        if result.stderr.strip():
            print("stderr:", result.stderr)

    server.shutdown()
    server.server_close()
    lines.append("SUMMARY: %d passed, %d failed" % (len(cases) - failed, failed))
    EVIDENCE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(lines[-1])
    print("evidence saved to:", EVIDENCE)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
