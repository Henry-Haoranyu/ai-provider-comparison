import pytest
from unittest.mock import patch, MagicMock
from app import app
from werkzeug.security import generate_password_hash


class FakeKey:
    def id(self):
        return 123


class FakeUser:
    username = "haoran123"
    email = "haoranyu0610@gmail.com"
    password_hash = generate_password_hash("123456")
    key = FakeKey()

    class CreatedAt:
        def strftime(self, fmt):
            return "June 28, 2026"

    created_at = CreatedAt()


@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["SECRET_KEY"] = "test-secret"
    with app.test_client() as client:
        yield client


def test_home_page_loads_when_logged_out(client):
    assert client.get("/").status_code == 200


def test_login_page_loads(client):
    assert client.get("/login").status_code == 200


def test_register_page_loads(client):
    assert client.get("/register").status_code == 200


def test_register_missing_fields(client):
    response = client.post("/register", data={
        "username": "",
        "email": "",
        "password": "",
        "confirm_password": ""
    })
    assert b"All fields are required" in response.data


def test_register_passwords_do_not_match(client):
    response = client.post("/register", data={
        "username": "abc",
        "email": "abc@test.com",
        "password": "123456",
        "confirm_password": "654321"
    })
    assert b"Passwords do not match" in response.data


def test_register_password_too_short(client):
    response = client.post("/register", data={
        "username": "abc",
        "email": "abc@test.com",
        "password": "123",
        "confirm_password": "123"
    })
    assert b"Password must be at least 6 characters" in response.data


@patch("app.get_user_by_username", return_value=FakeUser())
def test_register_username_exists(mock_user, client):
    response = client.post("/register", data={
        "username": "haoran123",
        "email": "new@test.com",
        "password": "123456",
        "confirm_password": "123456"
    })
    assert b"Username already exists" in response.data


@patch("app.get_user_by_username", return_value=None)
@patch("app.get_user_by_email", return_value=FakeUser())
def test_register_email_exists(mock_email, mock_username, client):
    response = client.post("/register", data={
        "username": "newuser",
        "email": "haoranyu0610@gmail.com",
        "password": "123456",
        "confirm_password": "123456"
    })
    assert b"Email already registered" in response.data


@patch("app.get_user_by_username", return_value=None)
@patch("app.get_user_by_email", return_value=None)
@patch("app.create_user", return_value=FakeUser())
def test_register_success(mock_create, mock_email, mock_username, client):
    response = client.post("/register", data={
        "username": "newuser",
        "email": "new@test.com",
        "password": "123456",
        "confirm_password": "123456"
    }, follow_redirects=False)

    assert response.status_code == 302


def test_login_missing_fields(client):
    response = client.post("/login", data={
        "username": "",
        "password": ""
    })
    assert b"Username and password are required" in response.data


@patch("app.get_user_by_username", return_value=None)
def test_login_invalid_user(mock_user, client):
    response = client.post("/login", data={
        "username": "wrong",
        "password": "wrong"
    })
    assert b"Invalid username or password" in response.data


@patch("app.get_user_by_username", return_value=FakeUser())
def test_login_success(mock_user, client):
    response = client.post("/login", data={
        "username": "haoran123",
        "password": "123456"
    }, follow_redirects=False)

    assert response.status_code == 302


def test_ask_requires_login(client):
    response = client.post("/ask", json={"message": "Hello"})
    assert response.status_code == 401
    assert response.get_json()["error"] == "Please login"


def test_ask_empty_message(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 123

    response = client.post("/ask", json={"message": ""})
    assert response.status_code == 400
    assert response.get_json()["error"] == "Empty message"


@patch("app.ai_client")
def test_ask_success(mock_ai_client, client):
    with client.session_transaction() as sess:
        sess["user_id"] = 123

    fake_response = MagicMock()
    fake_response.choices[0].message.content = "Hello from AI"
    mock_ai_client.chat.completions.create.return_value = fake_response

    response = client.post("/ask", json={"message": "Hello"})
    assert response.status_code == 200
    assert response.get_json()["answer"] == "Hello from AI"


def test_logout(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 123

    response = client.get("/logout", follow_redirects=True)
    assert response.status_code == 200
    assert b"You have been logged out" in response.data


def test_profile_requires_login(client):
    response = client.get("/profile", follow_redirects=True)
    assert response.status_code == 200
    assert b"Please login to view your profile" in response.data
