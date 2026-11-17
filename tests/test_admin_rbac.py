import unittest

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.api.dependencies import (
    get_current_admin,
    require_admin_role,
)


class TestAdminRBAC(unittest.TestCase):
    def setUp(self):
        self.app = FastAPI()
        self.current_admin = None

        self.app.dependency_overrides[get_current_admin] = lambda: self.current_admin

        @self.app.get("/admin-operation")
        def admin_operation(
            admin: dict = Depends(require_admin_role("admin")),
        ):
            return {"message": "Admin access granted"}

        @self.app.get("/support-operation")
        def support_operation(
            admin: dict = Depends(require_admin_role("admin", "support")),
        ):
            return {"message": "Support access granted"}

        @self.app.get("/super-admin-operation")
        def super_admin_operation(
            admin: dict = Depends(require_admin_role("super_admin")),
        ):
            return {"message": "Super admin access granted"}

        self.client = TestClient(self.app)

    def tearDown(self):
        self.client.close()

    def set_admin_role(self, role):
        self.current_admin = {
            "admin_id": "test-admin-001",
            "full_name": "Test Admin",
            "email": "admin@shopbd.com",
            "role": role,
            "is_active": 1,
        }

    # ========================================================
    # SUPER ADMIN TESTS
    # ========================================================

    def test_super_admin_can_access_admin_operation(self):
        self.set_admin_role("super_admin")

        response = self.client.get("/admin-operation")

        self.assertEqual(response.status_code, 200)

    def test_super_admin_can_access_support_operation(self):
        self.set_admin_role("super_admin")

        response = self.client.get("/support-operation")

        self.assertEqual(response.status_code, 200)

    def test_super_admin_can_access_super_admin_operation(self):
        self.set_admin_role("super_admin")

        response = self.client.get("/super-admin-operation")

        self.assertEqual(response.status_code, 200)

    # ========================================================
    # ADMIN TESTS
    # ========================================================

    def test_admin_can_access_admin_operation(self):
        self.set_admin_role("admin")

        response = self.client.get("/admin-operation")

        self.assertEqual(response.status_code, 200)

    def test_admin_can_access_support_operation(self):
        self.set_admin_role("admin")

        response = self.client.get("/support-operation")

        self.assertEqual(response.status_code, 200)

    def test_admin_cannot_access_super_admin_operation(self):
        self.set_admin_role("admin")

        response = self.client.get("/super-admin-operation")

        self.assertEqual(response.status_code, 403)

    # ========================================================
    # SUPPORT TESTS
    # ========================================================

    def test_support_can_access_support_operation(self):
        self.set_admin_role("support")

        response = self.client.get("/support-operation")

        self.assertEqual(response.status_code, 200)

    def test_support_cannot_access_admin_operation(self):
        self.set_admin_role("support")

        response = self.client.get("/admin-operation")

        self.assertEqual(response.status_code, 403)

    def test_support_cannot_access_super_admin_operation(self):
        self.set_admin_role("support")

        response = self.client.get("/super-admin-operation")

        self.assertEqual(response.status_code, 403)

    # ========================================================
    # AUTHENTICATION TESTS
    # ========================================================

    def test_missing_token_returns_401(self):
        self.app.dependency_overrides.clear()

        response = self.client.get("/admin-operation")

        self.assertEqual(response.status_code, 401)

    def test_invalid_token_returns_401(self):
        self.app.dependency_overrides.clear()

        response = self.client.get(
            "/admin-operation",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )

        self.assertEqual(response.status_code, 401)

    # ========================================================
    # ROLE CONFIGURATION TESTS
    # ========================================================

    def test_invalid_role_configuration_raises_value_error(self):

        with self.assertRaises(ValueError):
            require_admin_role("owner")

    def test_empty_role_configuration_raises_value_error(self):

        with self.assertRaises(ValueError):
            require_admin_role()


if __name__ == "__main__":
    unittest.main()
