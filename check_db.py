from app.db.database import get_db_connection

with get_db_connection() as connection:
    tables = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'"
    ).fetchall()

    print("\nDatabase tables:")

    for table in tables:
        print("-", table["name"])
