from pathlib import Path
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QListWidget, QTableWidget, QTableWidgetItem, QPushButton,
    QMessageBox, QHeaderView, QLabel, QSplitter, QAbstractItemView,
    QCheckBox, QFrame, QLineEdit, QTextEdit, QDialog
)
from PySide6.QtCore import Qt, Signal, QMimeData
from logic import TransliterationManager, FolderRenamer
from logger import log, log_signal


class LogWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Журнал операций — RexRenamer")
        self.resize(700, 450)
        self.setWindowFlags(self.windowFlags() | Qt.WindowMinMaxButtonsHint)

        layout = QVBoxLayout(self)

        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setStyleSheet("""
            QTextEdit {
                font-family: 'Menlo', 'Monaco', monospace;
                font-size: 12px;
                background-color: #1e1e1e;
                color: #d4d4d4;
                border: none;
                padding: 8px;
            }
        """)

        btn_layout = QHBoxLayout()
        btn_save = QPushButton("💾 Сохранить копию")
        btn_clear = QPushButton("🗑 Очистить окно")
        btn_close = QPushButton("Закрыть")
        for btn in (btn_save, btn_clear, btn_close):
            btn.setMinimumHeight(32)
        btn_layout.addStretch()
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_clear)
        btn_layout.addWidget(btn_close)

        layout.addWidget(self.text_edit)
        layout.addLayout(btn_layout)

        btn_save.clicked.connect(self._save_copy)
        btn_clear.clicked.connect(self.text_edit.clear)
        btn_close.clicked.connect(self.hide)

        log_signal.new_log.connect(self._append_log)

    def _append_log(self, message: str):
        self.text_edit.append(message)
        scrollbar = self.text_edit.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def _save_copy(self):
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить журнал", "rexrenamer_log_export.txt", "Text Files (*.txt)"
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.text_edit.toPlainText())
            log.info(f"Журнал экспортирован: {path}")


class DropListWidget(QListWidget):
    folders_dropped = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DropOnly)
        self.setDefaultDropAction(Qt.CopyAction)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        paths = []
        mime: QMimeData = event.mimeData()
        if mime.hasUrls():
            for url in mime.urls():
                local_path = url.toLocalFile()
                if local_path:
                    p = Path(local_path)
                    if p.is_dir():
                        paths.append(p)
        if paths:
            self.folders_dropped.emit(paths)
            event.acceptProposedAction()
        else:
            event.ignore()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RexRenamer")
        self.resize(1050, 650)

        self.manager = TransliterationManager()
        self.renamer = FolderRenamer()
        self.folder_paths: list[Path] = []
        self._current_folder_name: str | None = None
        self._log_window = LogWindow(self)

        self._setup_ui()
        self._connect_signals()
        log.info("RexRenamer запущен")

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)

        left_panel = QVBoxLayout()
        left_label = QLabel("📁 Папки:")
        self.drop_list = DropListWidget()
        self.btn_remove = QPushButton("Удалить выбранные")
        left_panel.addWidget(left_label)
        left_panel.addWidget(self.drop_list)
        left_panel.addWidget(self.btn_remove)

        right_panel = QVBoxLayout()

        top_bar = QHBoxLayout()
        right_label = QLabel("✏️ Слова выбранной папки:")
        top_bar.addWidget(right_label)
        top_bar.addStretch()
        self.btn_logs = QPushButton("📋 Логи")
        self.btn_logs.setStyleSheet("""
            QPushButton {
                font-size: 11px;
                padding: 4px 10px;
                opacity: 0.6;
                border: 1px solid #ccc;
                border-radius: 4px;
                background: transparent;
            }
            QPushButton:hover { opacity: 1.0; background: #f0f0f0; }
        """)
        self.btn_logs.setCursor(Qt.PointingHandCursor)
        top_bar.addWidget(self.btn_logs)

        # Информационная панель о подпапках
        self.subfolder_info_frame = QFrame()
        self.subfolder_info_frame.setFrameStyle(QFrame.StyledPanel | QFrame.Sunken)
        self.subfolder_info_frame.setStyleSheet("""
            QFrame {
                background-color: #fff3cd;
                border: 1px solid #ffc107;
                border-radius: 4px;
                padding: 6px;
            }
        """)
        subfolder_info_layout = QHBoxLayout(self.subfolder_info_frame)
        subfolder_info_layout.setContentsMargins(8, 4, 8, 4)
        self.subfolder_info_label = QLabel()
        self.subfolder_info_label.setWordWrap(True)
        self.subfolder_info_label.setStyleSheet("font-size: 12px; color: #856404; background: transparent; border: none;")
        subfolder_info_layout.addWidget(self.subfolder_info_label)
        self.subfolder_info_frame.setVisible(False)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Слово", "Транскрипция", "Удалить", "Ключ"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Fixed)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.setColumnWidth(2, 70)
        self.table.setColumnWidth(3, 60)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)

        preview_frame = QFrame()
        preview_frame.setFrameStyle(QFrame.StyledPanel | QFrame.Sunken)
        preview_layout = QVBoxLayout(preview_frame)
        preview_layout.setContentsMargins(10, 6, 10, 6)
        self.preview_label = QLabel("Выберите папку для предпросмотра")
        self.preview_label.setWordWrap(True)
        self.preview_label.setTextFormat(Qt.RichText)
        self.preview_label.setStyleSheet("font-size: 14px; padding: 4px;")
        preview_layout.addWidget(self.preview_label)

        path_label = QLabel("📂 Путь сохранения (относительно ready/):")
        self.path_input = QLineEdit()
        self.path_input.setPlaceholderText("Например: Озон/Никита")
        self.path_input.setStyleSheet("font-size: 13px; padding: 6px;")

        self.cb_use_ready = QCheckBox("Переносить/Копировать результат в папку ready/")
        self.cb_use_ready.setChecked(True)
        self.cb_use_ready.setStyleSheet("font-size: 13px; margin-top: 2px;")

        btn_layout = QHBoxLayout()
        self.btn_rename_one = QPushButton("Переименовать эту")
        self.btn_rename_all = QPushButton("Переименовать все")
        for btn in (self.btn_rename_one, self.btn_rename_all):
            btn.setMinimumHeight(40)
            btn.setStyleSheet("font-size: 14px; font-weight: bold;")
        btn_layout.addWidget(self.btn_rename_one, stretch=1)
        btn_layout.addWidget(self.btn_rename_all, stretch=2)

        right_panel.addLayout(top_bar)
        right_panel.addWidget(self.subfolder_info_frame)
        right_panel.addWidget(self.table)
        right_panel.addWidget(preview_frame)
        right_panel.addWidget(path_label)
        right_panel.addWidget(self.path_input)
        right_panel.addWidget(self.cb_use_ready)
        right_panel.addLayout(btn_layout)

        splitter = QSplitter(Qt.Horizontal)
        left_widget = QWidget()
        left_widget.setLayout(left_panel)
        right_widget = QWidget()
        right_widget.setLayout(right_panel)
        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        main_layout.addWidget(splitter)

    def _connect_signals(self):
        self.drop_list.folders_dropped.connect(self._on_folders_dropped)
        self.btn_remove.clicked.connect(self._remove_selected)
        self.btn_rename_one.clicked.connect(self._rename_selected)
        self.btn_rename_all.clicked.connect(self._rename_all)
        self.drop_list.currentRowChanged.connect(self._on_folder_selected)
        self.table.cellChanged.connect(self._on_translation_changed)
        self.btn_logs.clicked.connect(self._show_logs)

    def _show_logs(self):
        self._log_window.show()
        self._log_window.raise_()
        self._log_window.activateWindow()

    def _update_subfolder_info(self, path: Path):
        """Обновляет информационную панель о подпапках"""
        if not path.is_dir():
            self.subfolder_info_frame.setVisible(False)
            return

        subfolders = sorted([p.name for p in path.iterdir() if p.is_dir()])
        if subfolders:
            count = len(subfolders)
            names_preview = ", ".join(subfolders[:3])
            if count > 3:
                names_preview += f" и ещё {count - 3}"
            self.subfolder_info_label.setText(
                f"⚠️ Внутри найдено {count} подпапок: <b>{names_preview}</b>.<br>"
                f"Они будут переименованы и перенесены с именем и путём <b>этой</b> папки."
            )
            self.subfolder_info_frame.setVisible(True)
            log.debug(f"В папке {path.name} найдено {count} подпапок: {subfolders}")
        else:
            self.subfolder_info_label.setText(
                "ℹ️ Подпапок нет. Будет обработана сама эта папка."
            )
            self.subfolder_info_frame.setVisible(True)
            self.subfolder_info_frame.setStyleSheet("""
                QFrame {
                    background-color: #d1ecf1;
                    border: 1px solid #bee5eb;
                    border-radius: 4px;
                    padding: 6px;
                }
            """)
            self.subfolder_info_label.setStyleSheet("font-size: 12px; color: #0c5460; background: transparent; border: none;")

    def _reset_subfolder_info_style(self):
        """Сбрасывает стиль инфо-панели к предупреждению (желтый)"""
        self.subfolder_info_frame.setStyleSheet("""
            QFrame {
                background-color: #fff3cd;
                border: 1px solid #ffc107;
                border-radius: 4px;
                padding: 6px;
            }
        """)
        self.subfolder_info_label.setStyleSheet("font-size: 12px; color: #856404; background: transparent; border: none;")

    def _save_current_state(self):
        if self._current_folder_name is None:
            return

        state = []
        for row in range(self.table.rowCount()):
            orig_item = self.table.item(row, 0)
            trans_item = self.table.item(row, 1)
            cb_exclude = self.table.cellWidget(row, 2)
            cb_key = self.table.cellWidget(row, 3)
            if orig_item and trans_item and cb_exclude and cb_key:
                state.append({
                    "word": orig_item.text(),
                    "translit": trans_item.text(),
                    "excluded": cb_exclude.isChecked(),
                    "is_key": cb_key.isChecked()
                })
        self.manager.save_folder_state(self._current_folder_name, state)

        active_keys = [e["word"] for e in state if e.get("is_key", False)]
        current_path = self.path_input.text().strip()
        self.manager.save_path_binding(active_keys, current_path)
        if active_keys:
            log.debug(f"Сохранена привязка: {{{'|'.join(k.lower() for k in active_keys)}}} → {current_path}")

    def _on_folders_dropped(self, paths: list[Path]):
        new_paths = [p for p in paths if p not in self.folder_paths]
        if not new_paths:
            return
        self.folder_paths.extend(new_paths)
        for p in new_paths:
            self.drop_list.addItem(p.name)
        log.info(f"Загружено {len(new_paths)} папок: {[p.name for p in new_paths]}")
        if self.drop_list.currentRow() < 0:
            self.drop_list.setCurrentRow(0)
        else:
            self._update_preview()

    def _on_folder_selected(self, row: int):
        self._save_current_state()

        self.table.blockSignals(True)
        self.table.setRowCount(0)

        if row < 0 or row >= len(self.folder_paths):
            self.table.blockSignals(False)
            self._current_folder_name = None
            self.preview_label.setText("Выберите папку для предпросмотра")
            self.path_input.clear()
            self.subfolder_info_frame.setVisible(False)
            return

        path = self.folder_paths[row]
        self._current_folder_name = path.name
        state = self.manager.get_folder_state(path.name)

        # Обновляем информацию о подпапках
        self._reset_subfolder_info_style()
        self._update_subfolder_info(path)

        for entry in state:
            r = self.table.rowCount()
            self.table.insertRow(r)

            orig_item = QTableWidgetItem(entry["word"])
            orig_item.setFlags(orig_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(r, 0, orig_item)

            trans_item = QTableWidgetItem(entry["translit"])
            self.table.setItem(r, 1, trans_item)

            cb_exclude = QCheckBox()
            cb_exclude.setChecked(entry["excluded"])
            cb_exclude.clicked.connect(
                lambda checked, w=entry["word"]: self._on_exclude_clicked(w, checked)
            )
            self.table.setCellWidget(r, 2, cb_exclude)

            cb_key = QCheckBox()
            cb_key.setChecked(entry.get("is_key", False))
            cb_key.clicked.connect(
                lambda checked, w=entry["word"]: self._on_key_clicked(w, checked)
            )
            self.table.setCellWidget(r, 3, cb_key)

        self.table.blockSignals(False)

        active_keys = self.manager.get_active_keys_for_folder(path.name)
        auto_path = self.manager.get_path_for_keys(active_keys)
        self.path_input.setText(auto_path)

        log.debug(f"Выбрана папка: {path.name} | Ключи: {active_keys or 'нет'} | Путь: {auto_path or '(пусто)'}")
        self._update_preview()

    def _on_translation_changed(self, row: int, col: int):
        if col != 1:
            return
        orig_item = self.table.item(row, 0)
        trans_item = self.table.item(row, 1)
        if not orig_item or not trans_item:
            return
        word = orig_item.text()
        new_trans = trans_item.text()
        self.manager.update_translation(word, new_trans)
        if self._current_folder_name:
            state = self.manager.get_folder_state(self._current_folder_name)
            for entry in state:
                if entry["word"].lower() == word.lower():
                    entry["translit"] = new_trans
        log.info(f"Транслитерация обновлена: '{word}' → '{new_trans}'")
        self._update_preview()

    def _on_exclude_clicked(self, word: str, checked: bool):
        self.manager.set_word_excluded(word, checked)
        if self._current_folder_name:
            state = self.manager.get_folder_state(self._current_folder_name)
            for entry in state:
                if entry["word"].lower() == word.lower():
                    entry["excluded"] = checked
        action = "исключено" if checked else "возвращено"
        log.info(f"Слово '{word}' {action}")
        self._update_preview()

    def _on_key_clicked(self, word: str, checked: bool):
        if self._current_folder_name:
            state = self.manager.get_folder_state(self._current_folder_name)
            for entry in state:
                if entry["word"].lower() == word.lower():
                    entry["is_key"] = checked
            self.manager.save_folder_state(self._current_folder_name, state)

        active_keys = self.manager.get_active_keys_for_folder(self._current_folder_name)
        auto_path = self.manager.get_path_for_keys(active_keys)
        self.path_input.setText(auto_path)

        action = "помечено ключом" if checked else "снята метка ключа"
        log.debug(f"Слово '{word}' {action} | Активные ключи: {active_keys}")

    def _update_preview(self):
        row = self.drop_list.currentRow()
        if row < 0 or row >= len(self.folder_paths):
            self.preview_label.setText("Выберите папку для предпросмотра")
            return
        path = self.folder_paths[row]
        result = self.manager.build_folder_name_from_state(path.name)
        self.preview_label.setText(f"📂 <b>{result}</b>")

    def _remove_selected(self):
        row = self.drop_list.currentRow()
        if row < 0:
            return
        removed_name = self.folder_paths[row].name
        self.drop_list.takeItem(row)
        self.folder_paths.pop(row)
        if removed_name in self.manager.folder_states:
            del self.manager.folder_states[removed_name]
        log.info(f"Удалена из списка: {removed_name}")
        if self.drop_list.count() > 0:
            self.drop_list.setCurrentRow(min(row, self.drop_list.count() - 1))
        else:
            self._current_folder_name = None
            self.table.setRowCount(0)
            self.preview_label.setText("Выберите папку для предпросмотра")
            self.path_input.clear()
            self.subfolder_info_frame.setVisible(False)

    def _get_current_mapping(self, single: bool = False) -> list[dict]:
        if single:
            row = self.drop_list.currentRow()
            if row < 0:
                return []
            paths = [self.folder_paths[row]]
        else:
            self._save_current_state()
            paths = self.folder_paths

        mapping = []
        for p in paths:
            if p.exists():
                new_name = self.manager.build_folder_name_from_state(p.name)
                active_keys = self.manager.get_active_keys_for_folder(p.name)
                dest_subdir = self.manager.get_path_for_keys(active_keys)
                mapping.append({
                    "old_path": p,
                    "new_name": new_name,
                    "dest_subdir": dest_subdir
                })
        return mapping

    def _process(self, single: bool):
        mapping = self._get_current_mapping(single=single)
        if not mapping:
            msg = "Выберите папку в списке" if single else "Нет папок для обработки"
            QMessageBox.information(self, "Информация", msg)
            return

        use_ready = self.cb_use_ready.isChecked()
        mode = "копирование/перенос" if use_ready else "переименование на месте"
        scope = "одной" if single else "всех"
        log.info(f"▶ Запуск обработки {scope} папок ({mode})")

        errors = self.renamer.process_folders(mapping, use_ready=use_ready)

        if errors:
            for err in errors:
                log.error(err)
            QMessageBox.warning(self, "Ошибки", "\n".join(errors))
        else:
            count = len(mapping)
            for item in mapping:
                dest = item.get("dest_subdir", "")
                target_info = f" → ready/{dest}/{item['new_name']}" if dest else f" → ready/{item['new_name']}"
                log.info(f"✅ {item['old_path'].name}{target_info}")
            mode_text = "обработано" if use_ready else "переименовано на месте"
            QMessageBox.information(self, "Готово!", f"Успешно {mode_text}: {count} папок")
            log.info(f"✔ Обработка завершена: {count} папок успешно")
            if not single:
                self.drop_list.clear()
                self.folder_paths.clear()
                self.manager.folder_states.clear()
                self._current_folder_name = None
                self.table.setRowCount(0)
                self.preview_label.setText("Выберите папку для предпросмотра")
                self.path_input.clear()
                self.subfolder_info_frame.setVisible(False)
            else:
                self._update_preview()
                # Обновляем инфо о подпапках после обработки
                row = self.drop_list.currentRow()
                if row >= 0 and row < len(self.folder_paths):
                    self._reset_subfolder_info_style()
                    self._update_subfolder_info(self.folder_paths[row])

    def _rename_selected(self):
        self._process(single=True)

    def _rename_all(self):
        self._process(single=False)