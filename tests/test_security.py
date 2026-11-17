import unittest

from app.core.security import hash_password, verify_password


class TestPasswordSecurity(unittest.TestCase):
    def test_password_is_hashed(self):
        password = "ShopBD@12345"

        hashed = hash_password(password)

        self.assertNotEqual(password, hashed)
        self.assertTrue(hashed.startswith("$argon2"))

    def test_correct_password_is_verified(self):
        password = "ShopBD@12345"
        hashed = hash_password(password)

        self.assertTrue(verify_password(password, hashed))

    def test_wrong_password_is_rejected(self):
        hashed = hash_password("ShopBD@12345")

        self.assertFalse(verify_password("WrongPassword@123", hashed))

    def test_same_password_generates_different_hashes(self):
        password = "ShopBD@12345"

        first_hash = hash_password(password)
        second_hash = hash_password(password)

        self.assertNotEqual(first_hash, second_hash)

        self.assertTrue(verify_password(password, first_hash))
        self.assertTrue(verify_password(password, second_hash))

    def test_empty_password_is_rejected(self):
        with self.assertRaises(ValueError):
            hash_password("")

    def test_invalid_hash_returns_false(self):
        self.assertFalse(verify_password("ShopBD@12345", "invalid-hash"))


if __name__ == "__main__":
    unittest.main()
