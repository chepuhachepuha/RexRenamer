import sys
from PySide6.QtWidgets import QApplication
from window import MainWindow


def main():
    app = QApplication(sys.argv)

    # Оптимизация для macOS
    app.setStyle("Fusion")  # Или "macOS" если доступен
    app.setApplicationName("Folder Renamer")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()