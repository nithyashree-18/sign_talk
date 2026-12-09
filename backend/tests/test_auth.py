
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

BACKEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..")
)
sys.path.insert(0, BACKEND_DIR)

TEMP_DB = tempfile.TemporaryDirectory()
os.environ["SIGNTALK_DB_PATH"] = os.path.join(
    TEMP_DB.name, "test.db"
)

from routes import auth


class TestRegistration(unittest.TestCase):

    def setUp(self):
        conn = auth.get_db()
        conn.execute("DELETE FROM sessions")
        conn.execute("DELETE FROM users")
        conn.commit()
        conn.close()

    def test_successful_registration(self):
        data = auth.RegisterIn(
            name="Deepika",
            email="deepika@example.com",
            password="hello123"
        )

        result = auth.register(data)

        self.assertEqual(result, {"ok": True})

    def test_name_and_email_are_normalized(self):
        data = auth.RegisterIn(
            name="  Deepika  ",
            email="  DEEPIKA@example.com  ",
            password="hello123"
        )

        auth.register(data)

        conn = auth.get_db()
        user = conn.execute(
            "SELECT name, email FROM users"
        ).fetchone()
        conn.close()

        self.assertEqual(user["name"], "Deepika")
        self.assertEqual(user["email"], "deepika@example.com")

    def test_blank_name_is_rejected(self):
        with self.assertRaises(ValidationError):
            auth.RegisterIn(
                name="   ",
                email="deepika@example.com",
                password="hello123"
            )

    def test_blank_email_is_rejected(self):
        with self.assertRaises(ValidationError):
            auth.RegisterIn(
                name="Deepika",
                email="   ",
                password="hello123"
            )

    def test_short_password_is_rejected(self):
        data = auth.RegisterIn(
            name="Deepika",
            email="deepika@example.com",
            password="123"
        )

        with self.assertRaises(HTTPException) as error:
            auth.register(data)

        self.assertEqual(error.exception.status_code, 400)

    def test_duplicate_email_returns_conflict(self):
        data = auth.RegisterIn(
            name="Deepika",
            email="deepika@example.com",
            password="hello123"
        )

        auth.register(data)

        with self.assertRaises(HTTPException) as error:
            auth.register(data)

        self.assertEqual(error.exception.status_code, 409)

    def test_database_error_is_not_misreported(self):
        class BrokenConnection:
            def execute(self, *args):
                raise sqlite3.OperationalError("Database unavailable")

            def close(self):
                pass

        data = auth.RegisterIn(
            name="Deepika",
            email="deepika@example.com",
            password="hello123"
        )

        with patch.object(
            auth, "get_db", return_value=BrokenConnection()
        ):
            with self.assertRaises(sqlite3.OperationalError):
                auth.register(data)


if __name__ == "__main__":
    unittest.main()
