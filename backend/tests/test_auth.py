import pytest 
from werkzeug.security import generate_password_hash
from models import User
from app import db 

def test_user_registration(client):
    user_data = {
        "username": "testuser",
        "name": "Test User",
        "email": "test@example.com",
        "password": "pass1234"
    }

    response = client.post(
        "/users/register",
        json=user_data
        
    )

    assert response.status_code == 201

    data = response.get_json()

    assert data["user_id"] is not None
    assert data["message"] == "User registration completed"

    saved_user = User.query.filter_by(email="test@example.com").first()

    assert saved_user is not None
    assert saved_user.username == "testuser"

def test_registration_empty_body(client):
    response = client.post(
        "/users/register",
        json={}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Request body is required"

@pytest.mark.parametrize("missing_field",[
    "username",
    "name",
    "email",
    "password"
])

def test_registration_missing_field(client, missing_field):
    user_data ={
      "username":"testuser",
      "name":"Test User",
      "email": "test@example.com",
      "password": "password123"
    }

    user_data.pop(missing_field)

    response = client.post(
      "/users/register",
      json=user_data
    )

    assert response.status_code == 400

    data = response.get_json()

    assert data["error"] == "Username, Name, Email and Password are required"

@pytest.mark.parametrize("duplicate_field, expected_error",[
    ("username","Username already exists"),
    ("email","Email already exists"),
    ("phone_no","Phone_no already exists"),
])

def test_registration_duplicate_field(client, duplicate_field, expected_error):

    first_user = {
        "username": "user1",
        "name": "User One",
        "email": "user1@example.com",
        "password": "pass1234",
        "phone_no": "9876543210"
    }

    second_user = {
        "username": "user2",
        "name": "User Two",
        "email": "user2@example.com",
        "password": "password456",
        "phone_no": "9876543211"
    }

    second_user[duplicate_field] = first_user[duplicate_field]
    
    first_response = client.post(
        "/users/register",
        json=first_user
    )
    assert first_response.status_code == 201

    second_response = client.post(
        "/users/register",
        json=second_user
    )
    assert second_response.status_code == 409

    data = second_response.get_json()
    assert data["error"] == expected_error


@pytest.mark.parametrize("field, value, expected_error",[
    ("username", "ab", "Username must be between 3 and 30 characters"),
    ("username", "a"*31, "Username must be between 3 and 30 characters"),
    ("name", "a"*101, "Name cannot exceed 100 characters"),
    ("email", "testexample.com", "Invalid email address"),
    ("password", "abc1234", "Password must be atleast 8 characters"),
    ("phone_no", "12345", "Phone number must contain exactly 10 digits"),
])

def test_registration_invalid_field(client, field, value, expected_error):
    user_data = {
        "username": "testuser",
        "name": "Test User",
        "email": "test@example.com",
        "password": "password123",
    }

    user_data[field] = value

    response = client.post(
        "/users/register",
        json = user_data
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == expected_error


def create_login_user():
    user = User(
        username = "loginuser",
        name = "Login User",
        email = "login@example.com",
        password = generate_password_hash("password123")
    )

    db.session.add(user)
    db.session.commit()

    return user

def test_user_login(client):
    user = create_login_user()

    login_data = {
        "email": "login@example.com",
        "password": "password123"
    }

    response = client.post(
        "/users/login",
        json = login_data
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["message"] == "Login Successful"
    assert data["access_token"] is not None
    assert data["user_id"] == user.user_id
    assert data["username"] == "loginuser"
    assert data["name"] == "Login User"

def test_user_login_empty_body(client):
    response = client.post(
        "/users/login",
        json={}
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Request body is required"

@pytest.mark.parametrize("missing_field",[
    "email",
    "password"
])

def test_user_login_missing_field(client, missing_field):
    login_data ={
        "email": "login@example.com",
        "password": "password123"
    }

    login_data.pop(missing_field)

    response = client.post(
        "/users/login",
        json = login_data
    )

    assert response.status_code == 400
    assert response.get_json()[ "error"] == "Email and password required"

def test_user_login_nonexistent_email(client):
    response = client.post(
        "/users/login",
        json ={
            "email": "unknown@example.com",
            "password": "password123"
        }
    )

    assert response.status_code == 401
    assert response.get_json()["error"] == "Invalid Email or Password"

def test_user_login_incorrect_password(client):
    create_login_user()

    response = client.post(
        "/users/login",
        json={
            "email": "login@example.com",
            "password": "wrongpassword"
        }
    )

    assert response.status_code == 401
    assert response.get_json()["error"] == "Invalid Email or Password"

def test_user_login_email_normalization(client):
    user = create_login_user()

    response = client.post(
        "/users/login",
        json = {
            "email": "  LOGIN@EXAMPLE.COM  ",
            "password": "password123"
        }
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["user_id"] == user.user_id
    assert data["username"] == "loginuser"