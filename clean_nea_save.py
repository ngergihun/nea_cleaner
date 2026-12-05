"""Preview and remove files from neaSNOM export folders with Qt."""

import os
import sys
from itertools import product
from string import Template

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


STYLESHEET = Template("""
QMainWindow, QWidget#root {
    background-color: $background;
    color: $text;
    font-family: "Segoe UI";
    font-size: 13px;
}
QMessageBox { background-color: $card; }
QFrame#card {
    background-color: $card;
    border: 1px solid $card_border;
    border-radius: 6px;
}
QLabel { color: $text; }
QLabel#title { color: $title; font-size: 22px; font-weight: 600; }
QLabel#subtitle, QLabel#hint { color: $muted; }
QLabel#sectionTitle { color: $section_title; font-size: 15px; font-weight: 600; }
QLabel#category { color: $category; font-weight: 600; }
QLabel#status {
    color: $status_text;
    background-color: $status_background;
    border-radius: 3px;
    padding: 5px 10px;
}
QLineEdit, QListWidget {
    background-color: $background;
    color: $input_text;
    border: 1px solid $input_border;
    border-radius: 3px;
    padding: 6px;
    selection-background-color: $selection;
    selection-color: #ffffff;
}
QLineEdit { placeholder-text-color: $muted; }
QLineEdit:focus, QListWidget:focus { border: 1px solid $focus; }
QListWidget::item { padding: 4px; }
QListWidget::item:selected { background-color: $selection; color: #ffffff; }
QListWidget::indicator:unchecked {
    background-color: $card;
    border: 1px solid $muted;
    border-radius: 3px;
}
QCheckBox { color: $checkbox_text; spacing: 6px; padding: 2px; }
QPushButton {
    background-color: $button;
    color: $button_text;
    border: 1px solid $button_border;
    border-radius: 3px;
    padding: 6px 14px;
}
QPushButton:hover { background-color: $button_hover; }
QPushButton:pressed { background-color: $button_pressed; }
QPushButton:focus { border: 1px solid #42a5f5; }
QPushButton:disabled { background-color: $disabled_background; color: $disabled_text; border-color: $card_border; }
QPushButton#primary { background-color: #007acc; color: #ffffff; border-color: #007acc; }
QPushButton#primary:hover { background-color: #168de2; }
QPushButton#primary:pressed { background-color: #005a9e; }
QPushButton#delete { background-color: #a1260d; color: #ffffff; border-color: #c53920; }
QPushButton#delete:hover { background-color: #bf3218; }
QPushButton#delete:pressed { background-color: #7d1d0a; }
QPushButton#delete:disabled { background-color: $disabled_background; color: $disabled_text; border-color: $card_border; }
QScrollBar:vertical { background: $card; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: $scrollbar; min-height: 25px; border-radius: 4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
""")

THEMES = {
    "Dark": {
        "background": "#1e1e1e", "text": "#cccccc", "card": "#252526",
        "card_border": "#3c3c3c", "title": "#ffffff", "muted": "#a6a6a6",
        "section_title": "#f0f0f0", "category": "#bcbcbc",
        "status_text": "#c8dff0", "status_background": "#094771",
        "input_text": "#e6e6e6", "input_border": "#454545",
        "selection": "#094771", "focus": "#007acc", "checkbox_text": "#dedede",
        "button": "#3a3d41", "button_text": "#ffffff", "button_border": "#505357",
        "button_hover": "#50545a", "button_pressed": "#292b2e",
        "disabled_background": "#303030", "disabled_text": "#858585",
        "scrollbar": "#555555",
    },
    "Light": {
        "background": "#f4f5f7", "text": "#24292f", "card": "#ffffff",
        "card_border": "#d0d7de", "title": "#17212b", "muted": "#57606a",
        "section_title": "#24292f", "category": "#424a53",
        "status_text": "#06456f", "status_background": "#d9efff",
        "input_text": "#24292f", "input_border": "#a8b1ba",
        "selection": "#075b95", "focus": "#007acc", "checkbox_text": "#24292f",
        "button": "#f0f2f4", "button_text": "#24292f", "button_border": "#a8b1ba",
        "button_hover": "#e0e5e9", "button_pressed": "#cdd5dc",
        "disabled_background": "#e9ecef", "disabled_text": "#6e7781",
        "scrollbar": "#9ca6af",
    },
}


def filesystem_path(path):
    """Use extended-length paths on Windows, including network shares."""
    path = os.path.abspath(path)
    if os.name != "nt" or path.startswith("\\\\?\\"):
        return path
    if path.startswith("\\\\"):
        return "\\\\?\\UNC\\" + path[2:]
    return "\\\\?\\" + path


def matching_files(folder, patterns):
    """Find files whose names contain any selected, case-sensitive pattern."""
    def raise_walk_error(error):
        raise error

    root = filesystem_path(folder)
    matches = []
    for directory, _, filenames in os.walk(root, onerror=raise_walk_error):
        for name in filenames:
            if any(pattern in name for pattern in patterns):
                matches.append(os.path.relpath(os.path.join(directory, name), root))
    return sorted(matches)


class CleanupWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("neaSNOM file cleanup")
        self.resize(900, 760)
        self.setStyleSheet(STYLESHEET.substitute(THEMES["Dark"]))
        self.folder = ""

        container = QWidget()
        container.setObjectName("root")
        self.setCentralWidget(container)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(22, 12, 22, 12)
        layout.setSpacing(8)

        title = QLabel("File Cleanup")
        title.setObjectName("title")
        subtitle = QLabel("Select filters, review matches, and remove unwanted exports.")
        subtitle.setObjectName("subtitle")
        title_row = QHBoxLayout()
        title_row.addWidget(title)
        title_row.addStretch()
        self.theme_button = QPushButton("Light theme")
        self.theme_button.setCheckable(True)
        self.theme_button.toggled.connect(self.toggle_theme)
        title_row.addWidget(self.theme_button)
        layout.addLayout(title_row)
        layout.addWidget(subtitle)

        folder_card = QFrame()
        folder_card.setObjectName("card")
        folder_layout = QVBoxLayout(folder_card)
        folder_title = QLabel("1   Choose a folder")
        folder_title.setObjectName("sectionTitle")
        folder_layout.addWidget(folder_title)
        folder_row = QHBoxLayout()
        self.folder_label = QLineEdit()
        self.folder_label.setReadOnly(True)
        self.folder_label.setPlaceholderText("No folder selected")
        browse_button = QPushButton("Choose folder...")
        browse_button.clicked.connect(self.choose_folder)
        folder_row.addWidget(self.folder_label, 1)
        folder_row.addWidget(browse_button)
        folder_layout.addLayout(folder_row)
        layout.addWidget(folder_card)

        filter_card = QFrame()
        filter_card.setObjectName("card")
        filter_layout = QVBoxLayout(filter_card)
        filter_layout.setSpacing(5)
        filter_title = QLabel("2   Configure filters")
        filter_title.setObjectName("sectionTitle")
        filter_layout.addWidget(filter_title)
        filter_hint = QLabel("Select one or more options in each row to combine filename strings.")
        filter_hint.setObjectName("hint")
        filter_layout.addWidget(filter_hint)
        component_layout = QGridLayout()
        component_layout.setHorizontalSpacing(12)
        component_layout.setVerticalSpacing(2)
        self.components = {}
        categories = (
            ("Direction", (("Reverse (R-)", "R-"), ("Forward (empty)", ""))),
            ("Channel", tuple((value, value) for value in ("M", "O", "A", "B"))),
            ("Order", tuple((str(value), str(value)) for value in range(6))),
            ("Type", (("Amplitude (A)", "A"), ("Phase (P)", "P"))),
        )
        defaults = {
            "Direction": {"R-", ""},
            "Channel": {"M"},
            "Order": {"0", "2", "3", "4", "5"},
            "Type": {"A", "P"},
        }
        for row, (category, options) in enumerate(categories):
            category_label = QLabel(category)
            category_label.setObjectName("category")
            component_layout.addWidget(category_label, row, 0)
            self.components[category] = []
            for column, (label, value) in enumerate(options, 1):
                checkbox = QCheckBox(label)
                checkbox.setChecked(value in defaults[category])
                self.components[category].append((checkbox, value))
                component_layout.addWidget(checkbox, row, column)
                checkbox.toggled.connect(self.components_changed)
        filter_layout.addLayout(component_layout)
        self.combined_filters = QLineEdit()
        self.combined_filters.setReadOnly(True)
        self.combined_filters.setPlaceholderText("Combined filters appear here")
        filter_layout.addWidget(self.combined_filters)
        direction_hint = QLabel(
            "Forward uses no prefix, so its substring also matches reverse filenames."
        )
        direction_hint.setObjectName("hint")
        direction_hint.setWordWrap(True)
        filter_layout.addWidget(direction_hint)

        custom_label = QLabel("Custom filename strings (case-sensitive)")
        custom_label.setObjectName("category")
        filter_layout.addWidget(custom_label)
        self.custom_filters = QListWidget()
        self.custom_filters.setFixedHeight(56)
        gwy_filter = QListWidgetItem(".gwy")
        gwy_filter.setFlags(gwy_filter.flags() | Qt.ItemIsUserCheckable)
        gwy_filter.setCheckState(Qt.Unchecked)
        self.custom_filters.addItem(gwy_filter)
        self.custom_filters.itemChanged.connect(self.invalidate_preview)
        filter_layout.addWidget(self.custom_filters)
        custom_row = QHBoxLayout()
        self.new_custom_filter = QLineEdit()
        self.new_custom_filter.setPlaceholderText("Enter a custom filename string")
        self.new_custom_filter.returnPressed.connect(self.add_custom_filter)
        add_button = QPushButton("Add")
        add_button.clicked.connect(self.add_custom_filter)
        remove_button = QPushButton("Remove highlighted")
        remove_button.clicked.connect(self.remove_custom_filter)
        custom_row.addWidget(self.new_custom_filter, 1)
        custom_row.addWidget(add_button)
        custom_row.addWidget(remove_button)
        filter_layout.addLayout(custom_row)
        layout.addWidget(filter_card)

        preview_card = QFrame()
        preview_card.setObjectName("card")
        preview_layout = QVBoxLayout(preview_card)
        preview_title_row = QHBoxLayout()
        preview_title = QLabel("3   Review matching files")
        preview_title.setObjectName("sectionTitle")
        preview_title_row.addWidget(preview_title)
        preview_title_row.addStretch()
        self.scan_button = QPushButton("Preview matching files")
        self.scan_button.setObjectName("primary")
        self.scan_button.clicked.connect(self.scan)
        preview_title_row.addWidget(self.scan_button)
        preview_layout.addLayout(preview_title_row)
        preview_hint = QLabel("Uncheck files you want to keep before deleting.")
        preview_hint.setObjectName("hint")
        preview_layout.addWidget(preview_hint)
        self.files = QListWidget()
        preview_layout.addWidget(self.files, 1)

        selection_row = QHBoxLayout()
        select_button = QPushButton("Select all")
        select_button.clicked.connect(lambda: self.set_files_checked(True))
        clear_button = QPushButton("Select none")
        clear_button.clicked.connect(lambda: self.set_files_checked(False))
        self.delete_button = QPushButton("Delete selected files...")
        self.delete_button.setObjectName("delete")
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self.delete_selected)
        selection_row.addWidget(select_button)
        selection_row.addWidget(clear_button)
        selection_row.addStretch()
        selection_row.addWidget(self.delete_button)
        preview_layout.addLayout(selection_row)
        layout.addWidget(preview_card, 1)
        self.status = QLabel("Choose a folder and select filters.")
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.components_changed()
        self.status.setText("Choose a folder and review the filters.")

    def toggle_theme(self, light):
        theme = "Light" if light else "Dark"
        self.setStyleSheet(STYLESHEET.substitute(THEMES[theme]))
        self.theme_button.setText("Dark theme" if light else "Light theme")

    def selected_components(self):
        return [
            [value for checkbox, value in options if checkbox.isChecked()]
            for options in self.components.values()
        ]

    def components_changed(self):
        selections = self.selected_components()
        patterns = ["".join(parts) for parts in product(*selections)]
        text = ", ".join(patterns)
        self.combined_filters.setText(text)
        self.combined_filters.setToolTip(text)
        self.invalidate_preview()

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select a folder", self.folder)
        if folder:
            self.folder = folder
            self.folder_label.setText(folder)
            self.invalidate_preview()

    def add_custom_filter(self):
        pattern = self.new_custom_filter.text()
        if not pattern.strip():
            QMessageBox.warning(self, "Empty string", "Enter a non-empty filename string.")
            return
        if any(self.custom_filters.item(i).text() == pattern for i in range(self.custom_filters.count())):
            QMessageBox.warning(self, "Duplicate string", "This string is already in the list.")
            return
        item = QListWidgetItem(pattern)
        item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
        item.setCheckState(Qt.Checked)
        self.custom_filters.addItem(item)
        self.new_custom_filter.clear()
        self.invalidate_preview()

    def remove_custom_filter(self):
        row = self.custom_filters.currentRow()
        if row >= 0:
            self.custom_filters.takeItem(row)
            self.invalidate_preview()

    def invalidate_preview(self, *args):
        self.files.clear()
        self.delete_button.setEnabled(False)
        self.status.setText("Preview files again after changing the folder or filters.")

    def scan(self):
        selections = self.selected_components()
        self.invalidate_preview()
        if any(selections) and not all(selections):
            QMessageBox.warning(
                self, "Incomplete filter",
                "Select at least one option in each component row, or clear all component selections.",
            )
            return
        patterns = ["".join(parts) for parts in product(*selections)]
        patterns.extend(
            self.custom_filters.item(i).text()
            for i in range(self.custom_filters.count())
            if self.custom_filters.item(i).checkState() == Qt.Checked
        )
        if not patterns:
            QMessageBox.warning(self, "Missing filter", "Select component filters or add a custom string.")
            return
        if not self.folder:
            QMessageBox.warning(self, "Missing selection", "Choose a folder.")
            return
        try:
            matches = matching_files(self.folder, patterns)
        except OSError as error:
            QMessageBox.critical(self, "Scan failed", str(error))
            self.status.setText("Scan failed; no files are available for deletion.")
            return
        for path in matches:
            item = QListWidgetItem(path)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked)
            self.files.addItem(item)
        self.delete_button.setEnabled(bool(matches))
        self.status.setText(f"{len(matches)} matching files found in this folder and its subfolders.")

    def set_files_checked(self, checked):
        state = Qt.Checked if checked else Qt.Unchecked
        for i in range(self.files.count()):
            self.files.item(i).setCheckState(state)

    def delete_selected(self):
        selected = [
            self.files.item(i)
            for i in range(self.files.count())
            if self.files.item(i).checkState() == Qt.Checked
        ]
        if not selected:
            QMessageBox.information(self, "No files selected", "Select at least one file to delete.")
            return
        answer = QMessageBox.question(
            self,
            "Confirm permanent deletion",
            f"Permanently delete {len(selected)} selected files?\n\n"
            "This cannot be undone and does not use the Recycle Bin.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        failures = []
        deleted = 0
        for item in selected:
            try:
                os.remove(filesystem_path(os.path.join(self.folder, item.text())))
            except OSError as error:
                failures.append(f"{item.text()}: {error}")
            else:
                self.files.takeItem(self.files.row(item))
                deleted += 1
        self.delete_button.setEnabled(self.files.count() > 0)
        self.status.setText(f"Deleted {deleted} files; {len(failures)} failed.")
        if failures:
            QMessageBox.warning(self, "Some files could not be deleted", "\n".join(failures))
        else:
            QMessageBox.information(self, "Deletion complete", f"Deleted {deleted} files.")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CleanupWindow()
    window.show()
    sys.exit(app.exec())
