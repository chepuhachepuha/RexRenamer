import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from logic import FolderRenamer, TransliterationManager


class FolderDateTests(unittest.TestCase):
    def test_names(self):
        cases = {
            "Название 25.11 конец": "25.11 nazvanie konets",
            "25.11 Название конец": "25.11 nazvanie konets",
            "Название конец 25.11": "25.11 nazvanie konets",
            "Название_-25.11-_конец": "25.11 nazvanie konets",
            "Название 25.11 - 12": "25.11 nazvanie - 12",
            "Название конец": "nazvanie konets",
            "25.11": "25.11",
        }
        with TemporaryDirectory() as tmp, patch("logic.DICT_PATH", Path(tmp) / "dictionary.json"):
            manager = TransliterationManager()
            for original, expected in cases.items():
                with self.subTest(original=original):
                    self.assertEqual(manager.build_folder_name_from_state(original), expected)

    def test_does_not_extract_part_of_a_longer_number(self):
        for name in ("Папка 125.11", "Папка 25.111", "Папка 25.11.2026"):
            with self.subTest(name=name):
                self.assertEqual(TransliterationManager.extract_date(name), (name, "", ""))

    def test_renames_folder_with_date_in_the_middle(self):
        with TemporaryDirectory() as tmp, patch("logic.DICT_PATH", Path(tmp) / "dictionary.json"):
            original = Path(tmp) / "Название 25.11 конец"
            original.mkdir()
            new_name = TransliterationManager().build_folder_name_from_state(original.name)
            errors = FolderRenamer.process_folders(
                [{"old_path": original, "new_name": new_name}], use_ready=False
            )
            self.assertEqual(errors, [])
            self.assertTrue((Path(tmp) / "25.11 nazvanie konets").is_dir())

    def test_transliterates_when_language_discovery_cannot_read_the_bundle(self):
        with (
            TemporaryDirectory() as tmp,
            patch("logic.DICT_PATH", Path(tmp) / "dictionary.json"),
            patch("transliterate.utils.ensure_autodiscover", side_effect=FileNotFoundError("languages")),
        ):
            manager = TransliterationManager()
            self.assertEqual(
                manager.build_folder_name_from_state("Никита 25.11 вечер"),
                "25.11 nikita vecher",
            )


if __name__ == "__main__":
    unittest.main()
