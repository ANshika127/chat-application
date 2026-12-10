import pytest 

from werkzeug.security import generate_password_hash
from flask_jwt_extended import create_access_token
from datetime import datetime

from app import db 
from models import User

def create_test_user():
    user = User(
      username= "testuser",
      name = "Test User",
      email = "test@example.com",
      password = generate_password_hash("password123")
    )
  
    db.session.add(user)
    db.session.commit()

    return user 

def get_auth_headers(user):
    access_token = create_access_token(
      identity = str(user.user_id)
    )

    return {
      "Authorization": f"Bearer {access_token}"
    }

def test_get_users_returns_other_users_only(client):
    current_user = create_test_user()

    other_user = User(
        username="otheruser",
        name="Other User",
        email="other@example.com",
        password=generate_password_hash("password1234")
    )

    db.session.add(other_user)
    db.session.commit()

    headers = get_auth_headers(current_user)

    response = client.get("/users", headers=headers)

    assert response.status_code == 200
    data = response.get_json()

    assert len(data["users"]) == 1
    assert data["users"][0] == {
        "user_id": other_user.user_id,
        "username": "otheruser",
        "name": "Other User"
    }

def test_get_users_without_token(client):
    response = client.get("/users")

    assert response.status_code == 401


def test_get_current_user(client):
    user = create_test_user()
    headers = get_auth_headers(user)

    response = client.get("/users/me",headers=headers)

    assert response.status_code == 200

    data = response.get_json()

    assert data == {
        "user_id": user.user_id,
        "username": "testuser",
        "name": "Test User",
        "email": "test@example.com",
        "phone_no": None,
        "dob": None,
        "profile_picture": None,
        "bio": None
    }

def test_get_current_user_without_token(client):
    response = client.get("/users/me")

    assert response.status_code == 401

def test_get_current_user_not_found(client):
    access_token = create_access_token(identity="9999")

    headers = {
      "Authorization": f"Bearer {access_token}"
    }

    response = client.get("/users/me", headers=headers)

    assert response.status_code == 404
    assert response.get_json()["error"] == "User Not Found"

def test_update_current_user(client):
      user = create_test_user()

      headers = get_auth_headers(user)

      payload = {
          "name": "Updated Name",
          "username": "updateduser",
          "phone_no": "9876543210",
          "bio": "This is my updated bio",
          "profile_picture": "profile.jpg"
      }

      response = client.put(
          "/users/me",
          json=payload,
          headers=headers
      )

      assert response.status_code == 200
      assert response.get_json()["message"] == "Profile updated successfully"

      updated_user = db.session.get(User, user.user_id)

      assert updated_user.name == "Updated Name"
      assert updated_user.username == "updateduser"
      assert updated_user.phone_no == "9876543210"
      assert updated_user.bio == "This is my updated bio"
      assert updated_user.profile_picture == "profile.jpg"

def test_update_current_user_partial(client):
    user = create_test_user()
    headers = get_auth_headers(user)

    original_username = user.username
    original_name = user.name
    original_email = user.email

    payload = {
        "bio" : "Learning Flask and testing"
    }

    response = client.put(
        "/users/me",
        json=payload,
        headers=headers
    )
    
    assert response.status_code == 200

    updated_user = db.session.get(User,user.user_id)

    assert updated_user.bio == "Learning Flask and testing"

    assert updated_user.username == original_username
    assert updated_user.name == original_name
    assert updated_user.email == original_email


def test_update_current_user_empty_body(client):
    user = create_test_user()
    headers=get_auth_headers(user)

    response = client.put(
        "/users/me",
        json = {},
        headers=headers
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Request body must be a non-empty JSON object"


@pytest.mark.parametrize("payload, expected_error",[
    ({"username": "ab"},"Username must be between 3 and 30 characters"),
    ({"username": "a"*31},"Username must be between 3 and 30 characters"),
    ({"name": ""},"Name cannot be empty"),
    ({"name": "a"*101},"Name cannot exceed 100 characters"),
    ({"phone_no": "13245"},"Phone number must contain exactly 10 digits"),
])

def test_update_current_user_invalid_fields(client,payload,expected_error):
    user = create_test_user()
    headers = get_auth_headers(user)

    response = client.put(
        "/users/me",
        json=payload,
        headers=headers
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == expected_error

@pytest.mark.parametrize("payload,expected_error",[
    ({"username": "otheruser"},"Username already exists"),
    ({"phone_no": "9876543210"},"Phone number already exists"),
])

def test_update_current_user_duplicate_fields(client,payload,expected_error):
    user = create_test_user()
    headers = get_auth_headers(user)

    other_user = User(
        username="otheruser",
        name="Other User",
        email="other@example.com",
        password=generate_password_hash("password123"),
        phone_no="9876543210"
    )

    db.session.add(other_user)
    db.session.commit()

    response = client.put(
        "/users/me",
        json=payload,
        headers=headers
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == expected_error

def test_update_current_user_dob(client):
    user = create_test_user()
    headers = get_auth_headers(user)

    payload = {
        "dob": "2005-08-15"
    }

    response = client.put(
        "/users/me",
        json=payload,
        headers=headers
    )

    assert response.status_code == 200

    updated_user = db.session.get(User, user.user_id)

    assert updated_user.dob.isoformat() == "2005-08-15"

def test_update_current_user_invalid_dob(client):
    user = create_test_user()
    headers = get_auth_headers(user)

    payload = {
        "dob": "2005-15-40"
    }

    response = client.put(
        "/users/me",
        json=payload,
        headers=headers
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "Invalid date format. Use YYYY-MM-DD"

def test_update_current_user_clear_dob(client):
    user = create_test_user()
    user.dob = datetime.strptime("2005-08-15", "%Y-%m-%d").date()
    db.session.commit()

    headers = get_auth_headers(user)

    response = client.put(
        "/users/me",
        json={"dob": ""},
        headers=headers
    )

    assert response.status_code == 200

    updated_user = db.session.get(User, user.user_id)
    assert updated_user.dob is None
    
def test_update_current_user_without_token(client):
    response = client.put(
        "/users/me",
        json={"name": "Updated Name"}
    )

    assert response.status_code == 401

@pytest.mark.parametrize("field, value", [
    ("username", 123),
    ("name", 123),
    ("phone_no", 9876543210),
    ("dob", 2005),
    ("profile_picture", 123),
    ("bio", 123),
])
def test_update_current_user_invalid_field_type(client, field, value):
    user = create_test_user()
    headers = get_auth_headers(user)

    response = client.put(
        "/users/me",
        json={field: value},
        headers=headers
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == f"{field} must be a string"