
import sqlite3
from getpass import getpass

from app.core.security import hash_password
from app.db.database import create_admin


def main():
    print("\n=== ShopBD Initial Super Admin Setup ===\n")

    full_name = input("Admin full name: ").strip()
    email = input("Admin email: ").strip().lower()

    if not full_name or not email:
        print("Error: Name and email are required.")
        return

    password = getpass("Create password (minimum 12 characters): ")
    confirm_password = getpass("Confirm password: ")

    if len(password) < 12:
        print("Error: Password must be at least 12 characters.")
        return

    if password != confirm_password:
        print("Error: Passwords do not match.")
        return

    try:
        password_hash = hash_password(password)

        admin_id = create_admin(
            full_name=full_name,
            email=email,
            password_hash=password_hash,
            role="super_admin",
        )

        print("\nSuper Admin created successfully!")
        print("Admin ID:", admin_id)
        print("Email:", email)
        print("Role: super_admin")

    except sqlite3.IntegrityError:
        print("\nError: This email may already exist.")

    except Exception as error:
        print("\nAdmin creation failed:", str(error))


if __name__ == "__main__":
    main()
