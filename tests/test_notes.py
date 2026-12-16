from io import BytesIO

from conftest import register, sign_in, token
from extensions import db
from models import Note

PDF = b"%PDF-1.7\n%%EOF\n"
FIELDS = {"title": "Cloud fundamentals", "subject": "Cloud Computing",
          "description": "Week one review.", "branch": "CSE", "semester": 5}


def upload(client, content=PDF, filename="Lecture.pdf"):
    return client.post("/upload", data={
        **FIELDS, "pdf": (BytesIO(content), filename), "csrf_token": token(client, "/upload"),
    })


def test_note_lifecycle(app, student):
    assert upload(student).status_code == 303
    assert FIELDS["title"] in student.get("/notes?q=fundamentals&semester=5&branch=CSE").text
    assert FIELDS["title"] in student.get("/notes?q=computing&subject=Cloud+Computing").text
    assert "No notes found" in student.get("/notes?semester=2").text
    assert "No notes found" in student.get("/notes?q=%25").text
    assert "Priya Shah" in student.get("/my-uploads").text
    assert student.head("/notes/1/download").status_code == 200
    response = student.get("/notes/1/download")
    assert response.data == PDF
    assert "attachment" in response.headers["Content-Disposition"]
    response.close()
    with app.app_context():
        note = db.session.get(Note, 1)
        path = app.config["UPLOAD_DIRECTORY"] / note.storage_key
        assert note.download_count == 1
        assert path.is_file()
    assert student.post("/notes/1/edit", data={
        **FIELDS, "title": "Updated notes", "csrf_token": token(student, "/notes/1/edit"),
    }).status_code == 303
    assert "Updated notes" in student.get("/my-uploads").text
    assert student.post("/notes/1/delete", data={
        "csrf_token": token(student, "/my-uploads"),
    }).status_code == 303
    assert student.get("/notes/1/download").status_code == 404
    assert not path.exists()


def test_owner_only(app, student):
    assert upload(student).status_code == 303
    other = app.test_client()
    assert other.get("/notes/1/download").status_code == 302
    register(other, "other@example.edu")
    sign_in(other, "other@example.edu")
    with other.get("/notes/1/download") as response:
        assert response.status_code == 200
    assert other.get("/notes/1/edit").status_code == 403
    csrf = token(other, "/notes")
    assert other.post("/notes/1/edit", data={**FIELDS, "csrf_token": csrf}).status_code == 403
    assert other.post("/notes/1/delete", data={"csrf_token": csrf}).status_code == 403


def test_reject_invalid_files(app, student):
    assert upload(student, b"not a pdf").status_code == 422
    assert upload(student, filename="wrong.png").status_code == 422
    assert upload(student, PDF + b"x" * app.config["MAX_FILE_BYTES"]).status_code == 422
    assert upload(student, PDF + b"x" * app.config["MAX_CONTENT_LENGTH"]).status_code == 413
    assert "No uploads yet" in student.get("/my-uploads").text


def test_browser_upload_returns_destination(student):
    response = student.post("/upload", data={
        **FIELDS, "pdf": (BytesIO(PDF), "Lecture.pdf"), "csrf_token": token(student, "/upload"),
    }, headers={"X-Requested-With": "XMLHttpRequest"})
    assert response.status_code == 201
    assert response.json["location"] == "/my-uploads"
    assert "Your note is now in the library." in student.get(response.json["location"]).text
