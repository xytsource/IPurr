import sys
import time
import tkinter as tk
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from IPurr import demo_state
from ipurr.model import ALL, Record
from ipurr.ui import App
from ipurr.window import enable_dpi


class DesktopTests(unittest.TestCase):
    def setUp(self):
        enable_dpi()
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("No graphical desktop available")
        self.root.withdraw()
        self.writes = []
        self.app = App(self.root, demo_state(), self.writes.append, demo=True)
        self.root.update()

    def tearDown(self):
        if hasattr(self, "app") and not self.app.closing:
            self.app.close()

    def test_theme_language_and_selection(self):
        first = self.app.session.state.records[0]
        self.app.tree.selection_set(first.id)
        self.app.toggle_theme()
        self.root.update()
        self.assertEqual(self.app.theme, "dark")
        self.assertEqual(self.app.selected(), first.id)
        self.app.change_language("en")
        self.root.update()
        self.assertEqual(self.app.tree.heading("name")["text"], "Name")
        self.assertEqual(self.app.selected(), first.id)

    def test_cat_click_and_language_without_data_changes(self):
        original = self.app.session.state
        self.app.cat_click()
        line = self.app.humor.line
        self.assertIsNotNone(line)
        self.app.render_speech(line)
        self.root.update()
        self.assertTrue(self.app.speech.winfo_ismapped())
        self.assertEqual(self.app.speech.cget("text"), line.es)
        self.app.change_language("en")
        self.app.render_speech(self.app.humor.line)
        self.root.update()
        self.assertEqual(self.app.speech.cget("text"), line.en)
        self.assertLessEqual(self.app.speech.winfo_rooty() + self.app.speech.winfo_height(),
                             self.app.cat_label.winfo_rooty())
        self.app.toggle_humor()
        self.root.update()
        self.assertFalse(self.app.speech.winfo_ismapped())
        self.assertFalse(self.app.humor.enabled)
        self.assertEqual(self.app.session.state, original)
        self.assertEqual(self.writes, [])

    def test_search_and_group(self):
        self.app.current_group = ALL
        self.app.search_placeholder = False
        self.app.query.set("192.0.2.10")
        self.app.refresh()
        self.assertEqual(len(self.app.tree.get_children()), 1)
        self.app.query.set("no matching record")
        self.app.refresh()
        self.assertEqual(len(self.app.tree.get_children()), 0)

    def test_commit_undo_and_redraw(self):
        initial = self.app.session.state
        record = Record.create(initial.groups[0].id, "New", "192.0.2.99", 443, "https")
        self.assertTrue(self.app.commit(initial.upsert(record)))
        self.assertTrue(self.app.tree.exists(record.id))
        self.app.undo()
        self.assertFalse(self.app.tree.exists(record.id))
        self.assertEqual(self.app.session.state, initial)
        self.assertEqual(len(self.writes), 2)

    def test_cancel_delete_does_not_modify(self):
        initial = self.app.session.state
        with patch.object(self.app, "ask", return_value=False):
            self.app.delete_record(initial.records[0].id)
        self.assertEqual(self.app.session.state, initial)
        self.assertEqual(self.writes, [])

    def test_typing_animation_and_resize(self):
        self.assertEqual(self.app.frame_index in range(4), True)
        self.app.celebrate("saved")
        if self.app.frame:
            original = self.app.window_rect()
            x, y, w, h = original
            work = self.app.workarea(original)
            dx = min(100, work[2] - x - w)
            dy = min(70, work[3] - y - h)
            self.app.start_resize(SimpleNamespace(x_root=x + w, y_root=y + h))
            self.app.move_resize(SimpleNamespace(x_root=x + w + dx, y_root=y + h + dy))
            self.app.end_drag()
            self.root.update()
            self.assertEqual(self.app.window_rect()[:2], original[:2])
            self.assertEqual(self.app.window_rect()[2:], (w + dx, h + dy))
        else:
            self.root.geometry("900x600")
            self.root.update()
        self.assertTrue(self.app.cat_label.winfo_exists())
        self.assertTrue(self.app.tree.winfo_exists())
        self.assertTrue(self.app.footer.winfo_ismapped())
        self.assertLessEqual(self.app.footer.winfo_rooty() + self.app.footer.winfo_height(),
                             self.root.winfo_rooty() + self.root.winfo_height() + 1)

    @unittest.skipUnless(sys.platform == "win32", "Requires Windows taskbar")
    def test_windows_chrome_minimize_restore(self):
        self.assertTrue(self.app.custom_chrome)
        frame = self.app.frame
        self.assertIsNotNone(frame)
        style = frame.user.GetWindowLongW(frame.handle, -16)
        exstyle = frame.user.GetWindowLongW(frame.handle, -20)
        self.assertFalse(style & 0x00C00000)
        self.assertFalse(style & 0x00010000)
        self.assertTrue(style & 0x00020000)
        self.assertTrue(exstyle & 0x00040000)
        original = frame.rect()
        for _ in range(3):
            self.app.minimize()
            self.root.update()
            time.sleep(.12)
            self.assertTrue(frame.minimized())
            frame.user.ShowWindow(frame.handle, 9)
            self.root.update()
            time.sleep(.12)
            self.assertFalse(frame.minimized())
        self.assertEqual(frame.rect(), original)

    @unittest.skipUnless(sys.platform == "win32", "Requires Windows custom window controls")
    def test_maximize_minimize_restore(self):
        original = self.app.window_rect()
        self.app.toggle_maximize()
        self.root.update()
        self.assertTrue(self.app.maximized)
        maximized = self.app.window_rect()
        left, top, right, bottom = self.app.workarea(maximized)
        self.assertEqual(maximized, (left, top, right - left, bottom - top))
        self.app.minimize()
        self.root.update()
        self.assertTrue(self.app.frame.minimized())
        self.app.frame.user.ShowWindow(self.app.frame.handle, 9)
        self.root.update()
        self.assertTrue(self.app.maximized)
        self.assertEqual(self.app.window_rect(), maximized)
        self.app.toggle_maximize()
        self.root.update()
        self.assertFalse(self.app.maximized)
        self.assertEqual(self.app.window_rect(), original)
