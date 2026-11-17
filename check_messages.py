from app.db.database import get_db_connection

SESSION_ID = "e22d5667-62a4-4179-bf6b-c253b0467735"

with get_db_connection() as connection:
    messages = connection.execute(
        """
        SELECT role, content, created_at
        FROM chat_messages
        WHERE session_id = ?
        ORDER BY id ASC
        """,
        (SESSION_ID,),
    ).fetchall()

    print("\nConversation History:")

    for message in messages:
        print(f"\n{message['role'].upper()}:")
        print(message["content"])
        print("Time:", message["created_at"])

    print(f"\nTotal messages: {len(messages)}")
