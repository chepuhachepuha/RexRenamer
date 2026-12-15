import sys
from PySide6.QtWidgets import QApplication
from logic import TransliterationManager
from window import MainWindow


def main():
    if sys.argv[1:] == ["--check-transliteration"]:
        result = TransliterationManager().build_folder_name_from_state("Никита 25.11 вечер")
        sys.exit(0 if result == "25.11 nikita vecher" else 1)

    app = QApplication(sys.argv)

    # Оптимизация для macOS
    app.setStyle("Fusion")  # Или "macOS" если доступен
    app.setApplicationName("Folder Renamer")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
