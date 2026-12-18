import unittest
from types import SimpleNamespace
from unittest.mock import Mock, MagicMock
from IPurr import demo_state
from ipurr.icons import toolbar_icon
from ipurr.animation import TypingAnimation
from ipurr.humor import MascotHumor
from ipurr.ui import App


class LayoutTests(unittest.TestCase):
    def test_demo_groups(self):
        state = demo_state()
        self.assertEqual([g.name for g in state.groups], ["Grupo A", "Grupo B", "Grupo C"])
        self.assertEqual(len(state.records), 1)
        self.assertEqual(state.records[0].group, state.groups[0].id)

    def test_icons_transparent_and_distinct(self):
        icons = ["search", "moon", "sun", "minimize", "maximize", "restore", "close", "resize", "more", "add"]
        for size in (17, 34):
            images = [toolbar_icon(name, size, "#7452A2") for name in icons]
            self.assertEqual(len({image.tobytes() for image in images}), len(icons))
            for image in images:
                self.assertEqual(image.size, (size, size))
                self.assertEqual(image.mode, "RGBA")
                low, high = image.getchannel("A").getextrema()
                self.assertEqual(low, 0)
                self.assertGreater(high, 180)

    def make_app(self):
        app = App.__new__(App)
        app.frame = Mock()
        app.frame.minimized.return_value = False
        app.frame.position.return_value = True
        app.maximized = False
        app.restore_rectangle = None
        app.drag = app.resize_anchor = None
        app.window_rect = Mock(return_value=(100, 60, 790, 465))
        app.workarea = Mock(return_value=(0, 0, 1920, 1040))
        app.minimum = Mock(return_value=(690, 380))
        app.px = lambda n: n
        app.persist_settings = Mock()
        app.update_window_controls = Mock()
        app.show_error = Mock()
        return app

    def test_maximize_and_restore_previous_rectangle(self):
        app = self.make_app()
        app.toggle_maximize()
        self.assertTrue(app.maximized)
        self.assertEqual(app.restore_rectangle, (100, 60, 790, 465))
        app.frame.position.assert_called_with((0, 0, 1920, 1040))
        app.window_rect.return_value = (0, 0, 1920, 1040)
        app.toggle_maximize()
        self.assertFalse(app.maximized)
        self.assertIsNone(app.restore_rectangle)
        app.frame.position.assert_called_with((100, 60, 790, 465))

    def test_failed_maximize_does_not_change_state(self):
        app = self.make_app()
        app.frame.position.return_value = False
        app.toggle_maximize()
        self.assertFalse(app.maximized)
        self.assertIsNone(app.restore_rectangle)
        app.show_error.assert_called_once()

    def test_minimizing_maximized_window_keeps_restore_state(self):
        app = self.make_app()
        app.toggle_maximize()
        original = app.restore_rectangle
        app.minimize()
        app.frame.minimize.assert_called_once()
        self.assertTrue(app.maximized)
        self.assertEqual(app.restore_rectangle, original)

    def test_resize_grip_anchors_position(self):
        app = self.make_app()
        app.start_resize(SimpleNamespace(x_root=890, y_root=525))
        app.move_resize(SimpleNamespace(x_root=1030, y_root=600))
        app.frame.position.assert_called_with((100, 60, 930, 540))
        app.end_drag()
        self.assertIsNone(app.resize_anchor)

    def test_maximized_window_cannot_resize(self):
        app = self.make_app()
        app.maximized = True
        app.start_resize(SimpleNamespace(x_root=100, y_root=100))
        app.move_resize(SimpleNamespace(x_root=200, y_root=200))
        self.assertIsNone(app.resize_anchor)
        app.frame.position.assert_not_called()

    def test_scrollbar_visibility(self):
        app = App.__new__(App)
        bar = Mock()
        bar.winfo_manager.return_value = "grid"
        reveal, hide = Mock(), Mock()
        app.scrollbar_update(bar, "0.0", "1.0", reveal, hide)
        hide.assert_called_once()
        bar.winfo_manager.return_value = ""
        app.scrollbar_update(bar, "0.0", "0.5", reveal, hide)
        reveal.assert_called_once()

    def test_animation_interval_and_minimized_pause(self):
        app = App.__new__(App)
        app.closing = False
        app.minimized = Mock(return_value=False)
        app.root = Mock()
        app.root.winfo_viewable.return_value = True
        app.frame = None
        app.celebrate_until = 0.0
        app.celebration = None
        app.typing = TypingAnimation()
        app.humor = MascotHumor()
        app.root.grab_current.return_value = None
        app.render_speech = Mock()
        app.fit_mascot = Mock(return_value=True)
        app.mascot_size = 141
        app.frame_index = 1
        app.displayed_art = None
        app.cat_label = Mock()
        app.photo = Mock()
        app.px = lambda n: n
        app.tick()
        app.root.after.assert_called_with(80, app.tick)
        self.assertEqual(app.frame_index, 1)
        app.minimized.return_value = True
        app.cat_label.reset_mock()
        app.tick()
        app.root.after.assert_called_with(500, app.tick)
        app.cat_label.configure.assert_not_called()
        self.assertEqual(app.frame_index, 1)
