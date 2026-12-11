import pytest 

from werkzeug.security import generate_password_hash
from flask_jwt_extended import create_access_token

from app import db 
from models import User, Chat, Chat_participant

def create_test_user(username="testuser", email="test@example.com"):
    user = User(
      username= username,
      name = username.title(),
      email = email,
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

def create_test_chat(user1,user2):
    chat = Chat()

    db.session.add(chat)
    db.session.flush()

    participant1 = Chat_participant(
        chat_id = chat.chat_id,
        user_id = user1.user_id
    )
    participant2 = Chat_participant(
        chat_id = chat.chat_id,
        user_id = user2.user_id
    )

    db.session.add_all([participant1,participant2])
    db.session.commit()

    return chat

def test_create_chat_success(client):
    user1 = create_test_user()
    user2 = create_test_user("rahul","rahul@example.com")

    headers = get_auth_headers(user1)

    response = client.post(
        "/chats",
        json={"user_id": user2.user_id},
        headers = headers
    )

    assert response.status_code == 201

    data = response.get_json()

    assert data["message"] == "Chat created Successfully"
    assert "chat_id" in data 

    chat = db.session.get(Chat, data["chat_id"])

    assert chat is not None 

    participants = Chat_participant.query.filter_by(
        chat_id = data["chat_id"]
    ).all()

    participant_ids = {p.user_id for p in participants}

    assert participant_ids == {user1.user_id, user2.user_id}

def test_create_chat_without_authentication(client):
    response = client.post(
        "/chats",
        json={"user_id": 2}
    )

    assert response.status_code == 401

@pytest.mark.parametrize("request_body, expected_error",[
    ({},"Request body is required"),
    ({"something":"random"},"Target User ID is required")
])

def test_create_chat_invalid_request_body(client, request_body, expected_error):
    user = create_test_user()
    headers= get_auth_headers(user)

    response = client.post(
        "/chats",
        json=request_body,
        headers=headers
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == expected_error

@pytest.mark.parametrize("invalid_user_id",[
    "abc",
    "12.5",
    [], {}
])
def test_create_chat_with_invalid_user_id(client, invalid_user_id):
    user = create_test_user()
    headers = get_auth_headers(user)

    response = client.post(
        "/chats",
        json={"user_id": invalid_user_id},
        headers=headers
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "User ID must be an Integer"

def test_create_chat_with_self(client):
    user = create_test_user()
    headers = get_auth_headers(user)

    response = client.post(
        "/chats",
        json={"user_id": user.user_id},
        headers=headers
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "You cannot create a chat with yourself"


def test_create_chat_with_nonexistent_user(client):
    user = create_test_user()
    headers = get_auth_headers(user)

    response = client.post(
        "/chats",
        json={"user_id":9999},
        headers=headers
    )

    assert response.status_code == 404
    assert response.get_json()["error"] == "Target User Not Found"

def test_create_chat_when_chat_already_exists(client):
    user1 = create_test_user()
    user2 = create_test_user("rahul", "rahul@example.com")

    existing_chat = create_test_chat(user1,user2)

    headers = get_auth_headers(user1)

    response = client.post(
        "/chats",
        json={"user_id": user2.user_id},
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["message"] == "Chat already exists"
    assert data["chat_id"] == existing_chat.chat_id

    assert Chat.query.count() == 1
    assert Chat_participant.query.count() == 2


def test_get_chats_returns_empty_list_when_user_has_no_chats(client):
    user = create_test_user()
    headers = get_auth_headers(user)

    response = client.get(
        "/chats",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["chats"] == []

def test_get_chats_returns_user_chat_details(client):
    user1 = create_test_user()
    user2 = create_test_user("rahul", "rahul@example.com")

    chat = create_test_chat(user1, user2)

    headers = get_auth_headers(user1)

    response = client.get(
        "/chats",
        headers=headers
    )

    assert response.status_code == 200

    data = response.get_json()

    assert len(data["chats"]) == 1

    chat_data = data["chats"][0]

    assert chat_data["chat_id"] == chat.chat_id

    assert chat_data["other_user"] == {
        "user_id": user2.user_id,
        "username": "rahul",
        "name": "Rahul",
        "profile_picture": None
    }


def test_get_chats_returns_only_current_users_chats(client):
    user1 = create_test_user()
    user2 = create_test_user("rahul","rahul@example.com")
    user3 = create_test_user("priya","priya@example.com")
    user4 = create_test_user("aman","aman@example.com")

    chat1 = create_test_chat(user1, user2)
    create_test_chat(user3,user4)

    headers = get_auth_headers(user1)

    response = client.get(
        "/chats",
        headers=headers
    )

    assert response.status_code == 200
    data = response.get_json()

    assert len(data["chats"]) == 1
    assert data["chats"][0]["chat_id"] == chat1.chat_id
    assert data["chats"][0]["other_user"]["user_id"] == user2.user_id

def test_get_chats_without_authentication(client):
    response = client.get("/chats")

    assert response.status_code == 401
    