import pytest 

from werkzeug.security import generate_password_hash
from flask_jwt_extended import create_access_token

from app import db 
from models import User, Chat, Chat_participant, Messages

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

def create_test_message(
    chat,
    sender,
    content = "Hello, this is a test message",
    message_type = "text",
    status = "sent",
    reply_to_message_id = None
):

    message = Messages(
        chat_id = chat.chat_id,
        sender_id = sender.user_id,
        content = content,
        message_type = message_type,
        status = status,
        reply_to_message_id = reply_to_message_id
    )

    db.session.add(message)
    db.session.commit()

    return message

def test_send_message_success(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    headers = get_auth_headers(user1)

    response = client.post(
        f"/chats/{chat.chat_id}/messages",
        json={
            "content":"Hello World"
        },
        headers=headers
    )

    assert response.status_code == 201
    assert response.json["message"] == "Message sent successfully"
    assert "message_id" in response.json

    message = db.session.get(Messages,response.json["message_id"])

    assert message is not None
    assert message.chat_id == chat.chat_id
    assert message.sender_id == user1.user_id
    assert message.content == "Hello World"
    assert message.message_type == "text"
    assert message.status == "sent"
    assert message.reply_to_message_id is None

@pytest.mark.parametrize("message_type",[
    "text", "image", "video", "document", "gif", "audio"
])

def test_send_message_with_different_types(client,message_type):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)
    headers = get_auth_headers(user1)

    response = client.post(
        f"/chats/{chat.chat_id}/messages",
        json={
            "content":"Testing message type",
            "message_type": message_type
        },
        headers=headers
    )

    assert response.status_code == 201

    message = db.session.get(Messages,response.json["message_id"])

    assert message is not None
    assert message.message_type == message_type

@pytest.mark.parametrize("payload, expected_error",[
    ({},"Request Body is required"),
    ({"content": ""}, "Message Content is required"),
    ({"content": "   "}, "Message Content is required"),
    ({"content": "\n\t"}, "Message Content is required"),
])
def test_send_message_with_invalid_content(client, payload, expected_error):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)
    headers = get_auth_headers(user1)

    response = client.post(
        f"/chats/{chat.chat_id}/messages",
        json=payload,
        headers=headers
    )

    assert response.status_code == 400
    assert response.json["error"] == expected_error
    assert Messages.query.count() == 0


@pytest.mark.parametrize(
    "message_type",
    ["photo", "TEXT", "pdf", "", None, 123]
)
def test_send_message_with_invalid_type(client, message_type):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)
    headers = get_auth_headers(user1)

    response = client.post(
        f"/chats/{chat.chat_id}/messages",
        json={
            "content": "Testing invalid message type",
            "message_type": message_type
        },
        headers=headers
    )

    assert response.status_code == 400
    assert response.json["error"] == "Invalid message type "

    assert Messages.query.count() == 0

def test_send_message_without_authentication(client):
    response = client.post(
        "/chats/1/messages",
        json={
            "content": "Hello!"
        }
    )

    assert response.status_code == 401
    assert Messages.query.count() == 0

def test_send_message_to_nonexistent_chat(client):
    user = create_test_user()
    headers = get_auth_headers(user)

    response = client.post(
        "/chats/9999/messages",
        json={"content": "Hello!"},
        headers=headers
    )

    assert response.status_code == 404
    assert response.json["error"] == "Chat not found"
    assert Messages.query.count() == 0

def test_send_message_as_non_participant(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )
    outsider = create_test_user(
        username="outsider",
        email="outsider@example.com"
    )

    chat = create_test_chat(user1, user2)
    headers = get_auth_headers(outsider)

    response = client.post(
        f"/chats/{chat.chat_id}/messages",
        json={"content":"Hello"},
        headers=headers
    )

    assert response.status_code == 403
    assert response.json["error"] == "You are not a participant of this chat"
    assert Messages.query.count() == 0

@pytest.mark.parametrize("reply_id",[
    "abc","12",12.5,[],{}
])
def test_send_message_with_invalid_reply_id(client, reply_id):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )
    chat = create_test_chat(user1, user2)
    headers = get_auth_headers(user1)

    response = client.post(
        f"/chats/{chat.chat_id}/messages",
        json={
            "content": "This is a reply",
            "reply_to_message_id": reply_id
        },
        headers=headers
    )

    assert response.status_code == 400
    assert response.json["error"] == "reply_to_message_id should be an integer"
    assert Messages.query.count() == 0

def test_send_message_with_nonexistent_reply_id(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )
    chat = create_test_chat(user1, user2)
    headers = get_auth_headers(user1)
    response = client.post(
        f"/chats/{chat.chat_id}/messages",
        json={
            "content": "This is a reply",
            "reply_to_message_id": 9999
        },
        headers=headers
    )

    assert response.status_code == 404
    assert response.json["error"] == "Message you are trying to reply to does not exist"
    assert Messages.query.count() == 0

def test_send_message_replying_to_message_in_another_chat(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )
    user3 = create_test_user(
        username="user3",
        email="user3@example.com"
    )
    user4 = create_test_user(
        username="user4",
        email="user4@example.com"
    )

    chat1 = create_test_chat(user1, user2)
    chat2 = create_test_chat(user3, user4)

    existing_message = create_test_message(
        chat=chat2,
        sender=user3
    )

    headers = get_auth_headers(user1)

    response = client.post(
        f"/chats/{chat1.chat_id}/messages",
        json={
            "content": "This is a reply",
            "reply_to_message_id": existing_message.message_id
        },
        headers=headers
    )

    assert response.status_code == 400
    assert response.json["error"] == "You can only reply to messages of same chat"
    assert Messages.query.count() == 1

def test_send_message_as_reply_success(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    original_message = create_test_message(
        chat=chat,
        sender=user2,
        content="Hey,how are you?"
    )

    headers = get_auth_headers(user1)

    response = client.post(
        f"/chats/{chat.chat_id}/messages",
        json = {
            "content":"I'm good",
            "reply_to_message_id": original_message.message_id
        },
        headers=headers
    )

    assert response.status_code == 201
    assert response.json["message"] == "Message sent successfully"

    reply = db.session.get(Messages, response.json["message_id"])

    assert reply is not None
    assert reply.content == "I'm good"
    assert reply.sender_id == user1.user_id
    assert reply.chat_id == chat.chat_id
    assert reply.reply_to_message_id == original_message.message_id
    assert Messages.query.count() == 2

def test_get_messages_returns_empty_list(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)
    headers = get_auth_headers(user1)

    response = client.get(
        f"/chats/{chat.chat_id}/messages",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json["messages"] == []

def test_get_messages_returns_chat_messages(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    message1 = create_test_message(
        chat=chat,
        sender=user1,
        content="Hey!"
    )

    message2 = create_test_message(
        chat=chat,
        sender=user2,
        content="Hello!",
        message_type="image",
        status="delivered"
    )

    headers = get_auth_headers(user1)

    response = client.get(
        f"/chats/{chat.chat_id}/messages",
        headers=headers
    )

    assert response.status_code == 200

    messages = response.json["messages"]

    assert len(messages) == 2

    assert messages[0]["message_id"] == message1.message_id
    assert messages[0]["sender_id"] == user1.user_id
    assert messages[0]["content"] == "Hey!"
    assert messages[0]["message_type"] == "text"
    assert messages[0]["status"] == "sent"
    assert messages[0]["reply_to_message_id"] is None

    assert messages[1]["message_id"] == message2.message_id
    assert messages[1]["sender_id"] == user2.user_id
    assert messages[1]["content"] == "Hello!"
    assert messages[1]["message_type"] == "image"
    assert messages[1]["status"] == "delivered"
    assert messages[1]["reply_to_message_id"] is None

def test_get_messages_as_non_participant(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )
    outsider = create_test_user(
        username="outsider",
        email="outsider@example.com"
    )

    chat = create_test_chat(user1, user2)

    create_test_message(
        chat=chat,
        sender=user1,
        content="Private message"
    )

    headers = get_auth_headers(outsider)

    response = client.get(
        f"/chats/{chat.chat_id}/messages",
        headers=headers
    )

    assert response.status_code == 403
    assert response.json["error"] == "You are not participant of this chat"

def test_get_messages_from_nonexistent_chat(client):
    user = create_test_user()
    headers = get_auth_headers(user)

    response = client.get(
        "/chats/9999/messages",
        headers=headers
    )

    assert response.status_code == 404
    assert response.json["error"] == "Chat Not Found"

def test_get_messages_without_authentication(client):
    response = client.get("/chats/1/messages")

    assert response.status_code == 401

@pytest.mark.parametrize("limit",["0","101","-1"])
def test_get_messages_with_invalid_limit(client,limit):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)
    headers = get_auth_headers(user1)

    response = client.get(
        f"/chats/{chat.chat_id}/messages?limit={limit}",
        headers=headers
    )

    assert response.status_code == 400
    assert response.json["error"] == "Limit must be between 1 and 100"

@pytest.mark.parametrize("limit", [1, 100])
def test_get_messages_with_valid_limit(client, limit):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    test_messages = [
        Messages(
            chat_id=chat.chat_id,
            sender_id=user1.user_id,
            content=f"Message {i}",
            message_type="text",
            status="sent"
        )
        for i in range(101)
    ]

    db.session.add_all(test_messages)
    db.session.commit()

    headers = get_auth_headers(user1)

    response = client.get(
        f"/chats/{chat.chat_id}/messages?limit={limit}",
        headers=headers
    )

    assert response.status_code == 200

    messages = response.json["messages"]

    assert len(messages) == limit

    expected_ids = [
        message.message_id for message in test_messages
    ][-limit:]

    actual_ids = [
        message["message_id"] for message in messages
    ]

    assert actual_ids == expected_ids

def test_get_messages_before_specific_id(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    test_messages = [
        create_test_message(
            chat=chat,
            sender=user1,
            content=f"Message {i}"
        )
        for i in range(5)
    ]

    headers = get_auth_headers(user1)

    before_id = test_messages[3].message_id

    response = client.get(
        f"/chats/{chat.chat_id}/messages?before={before_id}",
        headers=headers
    )

    assert response.status_code == 200

    messages = response.json["messages"]

    expected_ids = [
        test_messages[0].message_id,
        test_messages[1].message_id,
        test_messages[2].message_id
    ]

    actual_ids = [
        message["message_id"] for message in messages
    ]

    assert actual_ids == expected_ids

def test_get_messages_before_id_with_limit(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    test_messages = [
        create_test_message(
            chat=chat,
            sender=user1,
            content=f"Message {i}"
        )
        for i in range(6)
    ]

    headers = get_auth_headers(user1)

    before_id = test_messages[5].message_id

    response = client.get(
        f"/chats/{chat.chat_id}/messages?before={before_id}&limit=2",
        headers=headers
    )

    assert response.status_code == 200

    messages = response.json["messages"]

    expected_ids = [
        test_messages[3].message_id,
        test_messages[4].message_id
    ]

    actual_ids = [
        message["message_id"] for message in messages
    ]

    assert actual_ids == expected_ids

def test_get_messages_before_earliest_id(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    first_message = create_test_message(
        chat=chat,
        sender=user1,
        content="First message"
    )

    create_test_message(
        chat=chat,
        sender=user2,
        content="Second message"
    )

    headers = get_auth_headers(user1)

    response = client.get(
        f"/chats/{chat.chat_id}/messages?before={first_message.message_id}",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json["messages"] == []

def test_delete_message_success(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username ="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    message = create_test_message(
        chat=chat,
        sender=user1,
        content="This message will be deleted"
    )

    headers = get_auth_headers(user1)

    response = client.delete(
        f"/messages/{message.message_id}",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json["message"] == "Message Deleted Successfully"

    deleted_message = db.session.get(Messages, message.message_id)
    assert deleted_message is None

def test_delete_message_without_authentication(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    message = create_test_message(
        chat=chat,
        sender=user1
    )

    response = client.delete(
        f"/messages/{message.message_id}"
    )

    assert response.status_code == 401

    existing_message = db.session.get(Messages, message.message_id)
    assert existing_message is not None

def test_delete_nonexistent_message(client):
    user1 = create_test_user()
    headers = get_auth_headers(user1)

    response = client.delete(
        "/messages/99999",
        headers=headers
    )

    assert response.status_code == 404
    assert response.json["error"] == "Message Not Found"

def test_delete_message_as_non_owner(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    message = create_test_message(
        chat=chat,
        sender=user1,
        content="This belongs to user1"
    )

    headers = get_auth_headers(user2)

    response = client.delete(
        f"/messages/{message.message_id}",
        headers=headers
    )

    assert response.status_code == 403
    assert response.json["error"] == "You can only delete your own messages"

    existing_message = db.session.get(Messages, message.message_id)
    assert existing_message is not None

def test_edit_message_success(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    message = create_test_message(
        chat=chat,
        sender=user1,
        content="Original message"
    )

    headers = get_auth_headers(user1)

    response = client.put(
        f"/messages/{message.message_id}",
        json={"content": "Updated message"},
        headers=headers
    )

    assert response.status_code == 200
    assert response.json["message"] == "Message updated successfully"

    updated_message = db.session.get(Messages, message.message_id)
    assert updated_message.content == "Updated message"

def test_edit_message_without_authentication(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    message = create_test_message(
        chat=chat,
        sender=user1,
        content="Original message"
    )

    response = client.put(
        f"/messages/{message.message_id}",
        json={"content": "Hacked message"}
    )

    assert response.status_code == 401

    existing_message = db.session.get(Messages, message.message_id)
    assert existing_message.content == "Original message"

def test_edit_nonexistent_message(client):
    user1 = create_test_user()
    headers = get_auth_headers(user1)

    response = client.put(
        "/messages/99999",
        json={"content": "Updated message"},
        headers=headers
    )

    assert response.status_code == 404
    assert response.json["error"] == "Message Not Found"

def test_edit_message_as_non_owner(client):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    message = create_test_message(
        chat=chat,
        sender=user1,
        content="Original message"
    )

    headers = get_auth_headers(user2)

    response = client.put(
        f"/messages/{message.message_id}",
        json={"content": "Modified by user2"},
        headers=headers
    )

    assert response.status_code == 403
    assert response.json["error"] == "You can only edit your own message"

    existing_message = db.session.get(Messages, message.message_id)
    assert existing_message.content == "Original message"

@pytest.mark.parametrize(
    "payload, expected_error",
    [
        ({}, "Request data is required"),
        ({"content": "   "}, "Message content is requried"),
    ]
)
def test_edit_message_with_invalid_content(
    client, payload, expected_error
):
    user1 = create_test_user()
    user2 = create_test_user(
        username="user2",
        email="user2@example.com"
    )

    chat = create_test_chat(user1, user2)

    message = create_test_message(
        chat=chat,
        sender=user1,
        content="Original message"
    )

    headers = get_auth_headers(user1)

    response = client.put(
        f"/messages/{message.message_id}",
        json=payload,
        headers=headers
    )

    assert response.status_code == 400
    assert response.json["error"] == expected_error

    existing_message = db.session.get(Messages, message.message_id)
    assert existing_message.content == "Original message"
