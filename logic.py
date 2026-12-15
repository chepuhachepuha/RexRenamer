import json
import os
import re
import shutil
import sys
from pathlib import Path
from transliterate.contrib.languages.ru.translit_language_pack import RussianLanguagePack

if sys.platform == "win32":
    _APP_SUPPORT = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "RexRenamer"
else:
    _APP_SUPPORT = Path.home() / "Library" / "Application Support" / "RexRenamer"
_APP_SUPPORT.mkdir(parents=True, exist_ok=True)

DICT_PATH = _APP_SUPPORT / "translit_dict.json"
DATE_PATTERN = re.compile(
    r'(?<!\d)(?<!\d\.)(?P<date>\d{2}\.\d{2})(?!\d|\.\d)'
    r'(?:\s*-\s*(?P<suffix>\d+)\s*$)?'
)


class TransliterationManager:
    def __init__(self):
        self.data = self._load_data()
        self.folder_states: dict[str, list[dict]] = {}

    @property
    def dictionary(self) -> dict:
        return self.data.get("translations", {})

    @property
    def excluded_words(self) -> set:
        return set(self.data.get("excluded_words", []))

    @property
    def path_bindings(self) -> dict:
        return self.data.get("path_bindings", {})

    @property
    def last_path(self) -> str:
        return self.data.get("last_path", "")

    def _load_data(self) -> dict:
        if not DICT_PATH.exists():
            if getattr(sys, 'frozen', False):
                old_path = Path(sys.executable).resolve().parent.parent.parent / "translit_dict.json"
            else:
                old_path = Path(__file__).resolve().parent / "translit_dict.json"
            if old_path.exists():
                shutil.copy2(old_path, DICT_PATH)

        if DICT_PATH.exists():
            try:
                with open(DICT_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if "translations" not in data:
                        data = {"translations": data, "excluded_words": []}
                    data.pop("key_words", None)
                    normalized_translations = {}
                    for k, v in data.get("translations", {}).items():
                        normalized_translations[k.lower()] = v
                    data["translations"] = normalized_translations
                    for key in ("path_bindings", "last_path"):
                        if key not in data:
                            data[key] = "" if key == "last_path" else {}
                    return data
            except (json.JSONDecodeError, ValueError):
                pass
        return {
            "translations": {},
            "excluded_words": [],
            "path_bindings": {},
            "last_path": ""
        }

    def _save_data(self):
        with open(DICT_PATH, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    @staticmethod
    def split_into_tokens(text: str) -> list[str]:
        tokens = re.findall(r'[A-Za-zА-Яа-яЁё0-9]+|[\s\-_]+', text)
        return tokens

    @staticmethod
    def extract_date(name: str) -> tuple[str, str, str]:
        match = DATE_PATTERN.search(name)
        if match:
            before = name[:match.start()].rstrip(' \t-_')
            after = name[match.end():].lstrip(' \t-_')
            name_without_date = " ".join(part for part in (before, after) if part)
            return name_without_date, match.group("date"), match.group("suffix") or ""
        return name, "", ""

    @staticmethod
    def _make_binding_key(words: list[str]) -> str:
        normalized = sorted(set(w.strip().lower() for w in words if w.strip()))
        return "|".join(normalized)

    def get_word_transliteration(self, word: str) -> str:
        stripped = word.strip()
        if not stripped or not any(c.isalnum() for c in stripped):
            return word
        if not any(c.isalpha() for c in stripped):
            return stripped
        lookup_key = stripped.lower()
        if lookup_key in self.dictionary:
            return self.dictionary[lookup_key]
        try:
            return RussianLanguagePack().translit(stripped, reversed=True)
        except Exception as e:
            import logging
            logging.getLogger("RexRenamer").error(
                f"Ошибка транслитерации '{word}': {type(e).__name__}: {e}"
            )
            return stripped

    def _find_matching_binding(self, folder_words: list[str]) -> tuple[list[str], str] | None:
        folder_words_lower = {w.lower() for w in folder_words}
        best_match = None
        best_count = 0

        for binding_key, path in self.path_bindings.items():
            if not binding_key:
                continue
            key_parts = set(binding_key.split("|"))
            if key_parts.issubset(folder_words_lower):
                count = len(key_parts)
                if count > best_count:
                    best_count = count
                    best_match = (binding_key.split("|"), path)

        return best_match

    def get_folder_state(self, original_name: str) -> list[dict]:
        if original_name in self.folder_states:
            return self.folder_states[original_name]

        name_without_date, _, _ = self.extract_date(original_name)
        tokens = self.split_into_tokens(name_without_date)

        words_list = []
        seen = set()
        for token in tokens:
            stripped = token.strip()
            if not stripped or not any(c.isalnum() for c in stripped):
                continue
            if stripped.lower() in seen:
                continue
            seen.add(stripped.lower())
            words_list.append(stripped)

        match = self._find_matching_binding(words_list)
        matched_keys_lower = set(match[0]) if match else set()

        state = []
        for word in words_list:
            state.append({
                "word": word,
                "translit": self.get_word_transliteration(word),
                "excluded": word.lower() in {w.lower() for w in self.excluded_words},
                "is_key": word.lower() in matched_keys_lower
            })

        self.folder_states[original_name] = state
        return state

    def save_folder_state(self, original_name: str, state: list[dict]):
        self.folder_states[original_name] = state

    def build_folder_name_from_state(self, original_name: str) -> str:
        state = self.get_folder_state(original_name)
        _, date_str, suffix = self.extract_date(original_name)

        parts = []
        for entry in state:
            if entry["excluded"]:
                continue
            parts.append(entry["translit"].lower())

        result = " ".join(parts)
        result = re.sub(r'\s+', ' ', result).strip()
        suffix_part = f" - {suffix}" if suffix else ""
        return " ".join(part for part in (date_str, result) if part) + suffix_part

    def update_translation(self, original_word: str, new_translit: str):
        lookup_key = original_word.strip().lower()
        if self.dictionary.get(lookup_key) != new_translit:
            self.data["translations"][lookup_key] = new_translit
            self._save_data()
            for name, state in self.folder_states.items():
                for entry in state:
                    if entry["word"].lower() == lookup_key:
                        entry["translit"] = new_translit

    def set_word_excluded(self, word: str, excluded: bool):
        current_lower = {w.lower() for w in self.excluded_words}
        changed = False
        if excluded and word.lower() not in current_lower:
            self.data["excluded_words"].append(word)
            changed = True
        elif not excluded and word.lower() in current_lower:
            self.data["excluded_words"] = [
                w for w in self.data["excluded_words"] if w.lower() != word.lower()
            ]
            changed = True
        if changed:
            self._save_data()
            for name, state in self.folder_states.items():
                for entry in state:
                    if entry["word"].lower() == word.lower():
                        entry["excluded"] = excluded

    def is_word_excluded(self, word: str) -> bool:
        return word.lower() in {w.lower() for w in self.excluded_words}

    def get_active_keys_for_folder(self, original_name: str) -> list[str]:
        state = self.get_folder_state(original_name)
        return [entry["word"] for entry in state if entry.get("is_key", False)]

    def get_path_for_keys(self, keys: list[str]) -> str:
        if not keys:
            return self.last_path
        binding_key = self._make_binding_key(keys)
        return self.path_bindings.get(binding_key, self.last_path)

    def save_path_binding(self, keys: list[str], path: str):
        self.data["last_path"] = path
        if keys:
            binding_key = self._make_binding_key(keys)
            self.data["path_bindings"][binding_key] = path
        self._save_data()

    @staticmethod
    def has_subfolders(path: Path) -> bool:
        """Проверяет наличие подпапок внутри директории"""
        if not path.is_dir():
            return False
        return any(p.is_dir() for p in path.iterdir())


class FolderRenamer:
    @staticmethod
    def _get_unique_path(base_path: Path) -> Path:
        if not base_path.exists():
            return base_path
        counter = 1
        while True:
            new_path = base_path.parent / f"{base_path.name}_{counter}"
            if not new_path.exists():
                return new_path
            counter += 1

    @staticmethod
    def process_folders(mapping: list[dict], use_ready: bool = True) -> list[str]:
        errors = []

        for item in mapping:
            root_path: Path = item["old_path"]
            new_name = item["new_name"].strip()
            dest_subdir = item.get("dest_subdir", "").strip()

            if not new_name:
                errors.append(f"Пустое имя для: {root_path.name}")
                continue

            subfolders = sorted([p for p in root_path.iterdir() if p.is_dir()]) \
                if root_path.is_dir() else []
            has_subs = len(subfolders) > 0

            if use_ready:
                ready_dir = root_path.parent / "ready"
                target_dir = ready_dir / dest_subdir if dest_subdir else ready_dir
                target_dir.mkdir(parents=True, exist_ok=True)

                if has_subs:
                    # Подпапки получают ИМЯ и ПУТ родителя
                    for sub in subfolders:
                        dest = FolderRenamer._get_unique_path(target_dir / new_name)
                        try:
                            shutil.move(str(sub), str(dest))
                        except OSError as e:
                            errors.append(f"Ошибка переноса {sub.name}: {e}")
                else:
                    dest = FolderRenamer._get_unique_path(target_dir / new_name)
                    try:
                        shutil.copytree(root_path, dest)
                    except OSError as e:
                        errors.append(f"Ошибка копирования {root_path.name}: {e}")
            else:
                if has_subs:
                    for sub in subfolders:
                        new_path = sub.parent / new_name
                        if sub == new_path:
                            continue
                        if new_path.exists():
                            errors.append(f"Целевая папка уже существует: {new_name}")
                            continue
                        try:
                            sub.rename(new_path)
                        except OSError as e:
                            errors.append(f"Ошибка переименования {sub.name}: {e}")
                else:
                    new_path = root_path.parent / new_name
                    if root_path == new_path:
                        continue
                    if new_path.exists():
                        errors.append(f"Целевая папка уже существует: {new_name}")
                        continue
                    try:
                        root_path.rename(new_path)
                    except OSError as e:
                        errors.append(f"Ошибка переименования {root_path.name}: {e}")

        return errors
