"""Exercise a deployed CloudNotes instance over its private HTTP endpoint."""

import argparse
import re
from http.cookiejar import CookieJar
from html.parser import HTMLParser
from secrets import token_hex
from urllib.error import HTTPError
from urllib.parse import urlencode, urlparse
from urllib.request import HTTPCookieProcessor, Request, build_opener


class TokenParser(HTMLParser):
    token = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "input" and attrs.get("name") == "csrf_token":
            self.token = attrs["value"]


class Browser:
    def __init__(self, base):
        self.base = base
        self.session = build_opener(HTTPCookieProcessor(CookieJar()))

    def request(self, path, data=None, content_type=None, expected=200):
        headers = {"Content-Type": content_type} if content_type else {}
        request = Request(self.base + path, data=data, headers=headers)
        try:
            response = self.session.open(request, timeout=25)
        except HTTPError as error:
            response = error
        with response:
            assert response.status == expected, f"{path}: expected {expected}, got {response.status}"
            return response.read(), urlparse(response.url).path

    def token(self, page):
        parser = TokenParser()
        parser.feed(self.request(page)[0].decode())
        assert parser.token, f"No CSRF token on {page}"
        return parser.token

    def post(self, page, fields, csrf_page=None, expected=200):
        data = {**fields, "csrf_token": self.token(csrf_page or page)}
        return self.request(page, urlencode(data).encode(), expected=expected)

    def register_and_login(self):
        identity = token_hex(8)
        credentials = {"email": f"smoke-{identity}@example.invalid", "password": token_hex(24)}
        _, path = self.post("/register", {
            **credentials, "full_name": "CloudNotes deployment check", "branch": "Smoke test", "semester": 3,
        })
        assert path == "/login"
        _, path = self.post("/login", credentials)
        assert path == "/dashboard"


def run(base):
    student = Browser(base)
    assert b"CloudNotes" in student.request("/")[0]
    assert b"--accent:" in student.request("/static/css/style.css")[0]
    assert student.request("/dashboard")[1] == "/login"
    student.register_and_login()

    title = f"Deployment check {token_hex(8)}"
    fields = {"title": title, "description": "Temporary deployment test",
              "branch": "Smoke test", "semester": 3, "subject": "Deployment"}
    boundary = token_hex(16)
    parts = []
    for name, value in {**fields, "csrf_token": student.token("/upload")}.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    pdf = b"%PDF-1.4\n%%EOF\n"
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="pdf"; filename="smoke.pdf"\r\n'
                 f'Content-Type: application/pdf\r\n\r\n'.encode() + pdf + f"\r\n--{boundary}--\r\n".encode())
    body, path = student.request("/upload", b"".join(parts), f"multipart/form-data; boundary={boundary}")
    assert path == "/my-uploads" and title.encode() in body
    download = re.search(rb'href="(/notes/\d+/download)"', body)[1].decode()
    note = download.rsplit("/", 1)[0]
    try:
        assert student.request(download)[0] == pdf
        filters = urlencode({"q": title, "branch": fields["branch"], "semester": 3, "subject": fields["subject"]})
        assert title.encode() in student.request(f"/notes?{filters}")[0]
        assert b"No notes found" in student.request(f"/notes?{filters.replace('semester=3', 'semester=4')}")[0]
        other = Browser(base)
        other.register_and_login()
        other.request(f"{note}/edit", expected=403)
        other.post(f"{note}/delete", {}, csrf_page="/notes", expected=403)
        edited, _ = student.post(f"{note}/edit", {**fields, "title": f"{title} edited"})
        assert f"{title} edited".encode() in edited
    finally:
        student.post(f"{note}/delete", {}, csrf_page="/my-uploads")
    student.request(download, expected=404)
    student.post("/logout", {}, csrf_page="/dashboard")
    assert student.request("/dashboard")[1] == "/login"
    print("Live smoke test passed. Two synthetic test accounts were retained.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", nargs="?", default="http://127.0.0.1:8080")
    run(parser.parse_args().base.rstrip("/"))
