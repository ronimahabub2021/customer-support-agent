import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.core import knowledge


class TestBusinessKnowledge(unittest.TestCase):

    def setUp(self):
        knowledge.load_business_knowledge.cache_clear()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.knowledge_file = Path(self.temp_dir.name) / "business.md"

    def tearDown(self):
        knowledge.load_business_knowledge.cache_clear()
        self.temp_dir.cleanup()

    def test_load_business_knowledge_successfully(self):
        self.knowledge_file.write_text(
            "# ShopBD\n\nDelivery charge: 60 BDT",
            encoding="utf-8",
        )

        with patch.object(knowledge, "KNOWLEDGE_FILE", self.knowledge_file):
            result = knowledge.load_business_knowledge()

        self.assertEqual(result, "# ShopBD\n\nDelivery charge: 60 BDT")

    def test_missing_business_file_raises_error(self):
        with patch.object(knowledge, "KNOWLEDGE_FILE", self.knowledge_file):
            with self.assertRaisesRegex(
                FileNotFoundError,
                "Business knowledge file not found",
            ):
                knowledge.load_business_knowledge()

    def test_empty_business_file_raises_error(self):
        self.knowledge_file.write_text("   \n  ", encoding="utf-8")

        with patch.object(knowledge, "KNOWLEDGE_FILE", self.knowledge_file):
            with self.assertRaisesRegex(
                ValueError,
                "Business knowledge file is empty",
            ):
                knowledge.load_business_knowledge()


if __name__ == "__main__":
    unittest.main(verbosity=2)
