from conftest import register, sign_in, token
from extensions import db
from models import User
from werkzeug.security import check_password_hash


def test_account_lifecycle(app, client):
    assert client.get("/dashboard").status_code == 302
    assert client.post("/register").status_code == 400
    assert register(client, "Student@Example.edu").status_code == 302
    assert "already uses that email" in register(client).text
    with app.app_context():
        user = db.session.scalar(db.select(User))
        assert user.email == "student@example.edu"
        assert check_password_hash(user.password_hash, "correct horse")
    assert "incorrect" in client.post("/login", data={
        "csrf_token": token(client, "/login"), "email": "student@example.edu", "password": "wrong",
    }).text
    assert sign_in(client).location == "/dashboard"
    assert "Priya Shah" in client.get("/dashboard").text
    assert "student@example.edu" in client.get("/profile").text
    assert client.post("/logout").status_code == 400
    assert client.post("/logout", data={"csrf_token": token(client, "/profile")}).status_code == 302
    assert client.get("/profile").status_code == 302


def test_public_pages_and_errors(app, client):
    @app.get("/test-error")
    def fail():
        raise RuntimeError("test")

    app.config["PROPAGATE_EXCEPTIONS"] = False
    assert "worth" in client.get("/").text
    assert client.get("/about").status_code == 200
    assert "Page not found" in client.get("/missing").text

    response = client.get("/test-error")
    assert response.status_code == 500
    assert "Something went wrong" in response.text
