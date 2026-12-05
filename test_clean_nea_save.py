import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from shiboken6 import delete
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from clean_nea_save import CleanupWindow, matching_files


class CleanupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "match-folder").mkdir()
        (self.root / "sample R-O0A.txt").write_text("a")
        (self.root / "match-folder" / "sample R-O0A.txt").write_text("b")
        (self.root / "match-folder" / "keep.txt").write_text("c")
        (self.root / "sample r-o0a.txt").write_text("d")
        self.window = CleanupWindow()
        self.addCleanup(delete, self.window)
        self.addCleanup(self.window.close)
        self.window.folder = str(self.root)

    def preview(self):
        self.select_components("Direction", "R-")
        self.select_components("Channel", "O")
        self.select_components("Order", "0")
        self.select_components("Type", "A")
        self.window.scan()

    def select_components(self, category, *values):
        for checkbox, value in self.window.components[category]:
            checkbox.setChecked(value in values)

    def clear_components(self):
        for category in self.window.components:
            self.select_components(category)

    def test_default_components_and_preview(self):
        self.assertEqual(self.window.selected_components(), [
            ["R-", ""], ["M"], ["0", "2", "3", "4", "5"], ["A", "P"],
        ])
        expected = {
            f"{direction}M{order}{kind}"
            for direction in ("R-", "")
            for order in (0, 2, 3, 4, 5)
            for kind in ("A", "P")
        }
        self.assertEqual(set(self.window.combined_filters.text().split(", ")), expected)
        self.assertEqual(self.window.combined_filters.toolTip(), self.window.combined_filters.text())
        (self.root / "sample R-M0A.txt").write_text("a")
        (self.root / "sample M5P.txt").write_text("b")
        self.window.scan()
        self.assertEqual(
            {self.window.files.item(i).text() for i in range(self.window.files.count())},
            {"sample R-M0A.txt", "sample M5P.txt"},
        )

    def test_theme_switch_preserves_preview_and_selection(self):
        self.preview()
        self.window.files.item(0).setCheckState(Qt.Unchecked)
        dark_style = self.window.styleSheet()
        self.assertEqual(self.window.theme_button.text(), "Light theme")

        self.window.theme_button.click()
        self.assertEqual(self.window.theme_button.text(), "Dark theme")
        self.assertIn("background-color: #f4f5f7", self.window.styleSheet())
        self.assertEqual(self.window.files.count(), 2)
        self.assertEqual(self.window.files.item(0).checkState(), Qt.Unchecked)
        self.assertTrue(self.window.delete_button.isEnabled())
        self.assertEqual(self.window.combined_filters.text(), "R-O0A")

        self.window.theme_button.click()
        self.assertEqual(self.window.theme_button.text(), "Light theme")
        self.assertEqual(self.window.styleSheet(), dark_style)
        self.assertEqual(self.window.files.item(0).checkState(), Qt.Unchecked)

    def test_matching_is_recursive_case_sensitive_and_filename_only(self):
        self.assertEqual(
            matching_files(str(self.root), [" R-O0A", " R-O0A"]),
            [os.path.join("match-folder", "sample R-O0A.txt"), "sample R-O0A.txt"],
        )
        self.assertEqual(matching_files(str(self.root), ["match-folder"]), [])
        self.assertEqual(matching_files(str(self.root), [" O0A"]), [])

    def test_cancel_and_individual_selection(self):
        self.preview()
        self.assertEqual(self.window.files.count(), 2)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.No):
            self.window.delete_selected()
        self.assertTrue((self.root / "sample R-O0A.txt").exists())
        self.window.files.item(0).setCheckState(Qt.Unchecked)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes), \
                patch.object(QMessageBox, "information"):
            self.window.delete_selected()
        self.assertFalse((self.root / "sample R-O0A.txt").exists())
        self.assertTrue((self.root / "match-folder" / "sample R-O0A.txt").exists())
        self.assertTrue((self.root / "match-folder" / "keep.txt").exists())
        self.assertEqual(self.window.files.count(), 1)

    def test_change_invalidates_preview(self):
        self.preview()
        self.select_components("Type")
        self.assertEqual(self.window.files.count(), 0)
        self.assertFalse(self.window.delete_button.isEnabled())

    def test_combinations_match_together(self):
        (self.root / "sample M2P.txt").write_text("e")
        (self.root / "sample R-M2P.txt").write_text("f")
        (self.root / "sample O2P.txt").write_text("g")
        self.select_components("Direction", "R-", "")
        self.select_components("Channel", "M", "O")
        self.select_components("Order", "2")
        self.select_components("Type", "P")
        self.assertEqual(
            self.window.combined_filters.text(),
            "R-M2P, R-O2P, M2P, O2P",
        )
        self.window.scan()
        found = {self.window.files.item(i).text() for i in range(self.window.files.count())}
        self.assertEqual(found, {
            "sample M2P.txt", "sample R-M2P.txt", "sample O2P.txt",
        })

    def test_forward_literal_matches_reverse_and_component_change_invalidates(self):
        self.select_components("Direction", "")
        self.select_components("Channel", "O")
        self.select_components("Order", "0")
        self.select_components("Type", "A")
        self.window.scan()
        self.assertEqual(self.window.files.count(), 2)
        self.select_components("Direction", "R-")
        self.assertEqual(self.window.files.count(), 0)
        self.assertFalse(self.window.delete_button.isEnabled())
        self.assertEqual(self.window.combined_filters.text(), "R-O0A")

    def test_incomplete_combination_is_rejected(self):
        self.preview()
        self.select_components("Type")
        with patch.object(QMessageBox, "warning") as warning:
            self.window.scan()
        warning.assert_called_once()
        self.assertIn("each component row", warning.call_args.args[2])
        self.assertEqual(self.window.files.count(), 0)
        self.assertFalse(self.window.delete_button.isEnabled())

    def test_empty_combination_is_rejected(self):
        self.clear_components()
        with patch.object(QMessageBox, "warning") as warning:
            self.window.scan()
        warning.assert_called_once()
        self.assertIn("add a custom string", warning.call_args.args[2])
        self.assertEqual(self.window.files.count(), 0)
        self.assertFalse(self.window.delete_button.isEnabled())

    def test_custom_filters_work_alone_and_alongside_components(self):
        self.clear_components()
        self.window.new_custom_filter.setText("keep.txt")
        self.window.add_custom_filter()
        self.window.scan()
        self.assertEqual(self.window.files.count(), 1)
        self.assertEqual(self.window.files.item(0).text(), os.path.join("match-folder", "keep.txt"))
        self.preview()
        self.assertEqual(self.window.files.count(), 3)
        self.window.custom_filters.item(1).setCheckState(Qt.Unchecked)
        self.assertEqual(self.window.files.count(), 0)
        self.window.scan()
        self.assertEqual(self.window.files.count(), 2)
        self.window.custom_filters.setCurrentRow(1)
        self.window.remove_custom_filter()
        self.assertEqual(self.window.files.count(), 0)
        self.assertEqual(self.window.custom_filters.count(), 1)

    def test_custom_filter_preserves_spaces_and_rejects_empty_or_duplicate(self):
        self.clear_components()
        self.window.new_custom_filter.setText(" R-O0A")
        self.window.add_custom_filter()
        self.assertEqual(self.window.custom_filters.item(1).text(), " R-O0A")
        self.window.scan()
        self.assertEqual(self.window.files.count(), 2)
        with patch.object(QMessageBox, "warning") as warning:
            self.window.new_custom_filter.setText("  ")
            self.window.add_custom_filter()
            self.window.new_custom_filter.setText(" R-O0A")
            self.window.add_custom_filter()
        self.assertEqual(warning.call_count, 2)
        self.assertEqual(self.window.custom_filters.count(), 2)

    def test_default_gwy_filter_requires_selection(self):
        self.clear_components()
        (self.root / "sample.gwy").write_text("g")
        item = self.window.custom_filters.item(0)
        self.assertEqual(item.text(), ".gwy")
        self.assertEqual(item.checkState(), Qt.Unchecked)
        item.setCheckState(Qt.Checked)
        self.window.scan()
        self.assertEqual(self.window.files.count(), 1)
        self.assertEqual(self.window.files.item(0).text(), "sample.gwy")

    def test_deletion_error_is_reported_and_failed_file_remains(self):
        self.preview()
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes), \
                patch.object(QMessageBox, "warning") as warning, \
                patch("clean_nea_save.os.remove", side_effect=PermissionError("denied")):
            self.window.delete_selected()
        self.assertEqual(self.window.files.count(), 2)
        self.assertIn("denied", warning.call_args.args[2])
        self.assertIn("2 failed", self.window.status.text())

    def test_scan_error_does_not_leave_stale_results(self):
        self.preview()
        with patch("clean_nea_save.matching_files", side_effect=PermissionError("denied")), \
                patch.object(QMessageBox, "critical") as critical:
            self.window.scan()
        self.assertEqual(self.window.files.count(), 0)
        self.assertFalse(self.window.delete_button.isEnabled())
        self.assertIn("denied", critical.call_args.args[2])


if __name__ == "__main__":
    unittest.main()
