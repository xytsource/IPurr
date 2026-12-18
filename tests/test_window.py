import unittest
from ipurr.window import bounded_geometry, valid_geometry, resize_geometry, workarea_geometry


class GeometryTests(unittest.TestCase):
    def test_restore_same_position(self):
        self.assertEqual(bounded_geometry((100, 100, 790, 465), (0, 0, 1920, 1040)), (100, 100, 790, 465))

    def test_negative_monitor(self):
        self.assertEqual(bounded_geometry((-1500, 60, 790, 465), (-1920, 0, 0, 1080)), (-1500, 60, 790, 465))

    def test_monitor_disconnected(self):
        self.assertEqual(bounded_geometry((-1500, 60, 790, 465), (0, 0, 1920, 1040)), (0, 60, 790, 465))

    def test_large_window(self):
        self.assertEqual(bounded_geometry((40, 40, 3840, 2160), (0, 0, 1280, 680)), (0, 0, 1280, 680))

    def test_minimum_window(self):
        self.assertEqual(bounded_geometry((40, 40, 10, 10), (0, 0, 1280, 680)), (40, 40, 690, 350))

    def test_screen_smaller_than_minimum(self):
        self.assertEqual(bounded_geometry((0, 0, 790, 465), (0, 0, 500, 300)), (0, 0, 500, 300))

    def test_taskbar_reserved_area(self):
        result = bounded_geometry((800, 900, 790, 465), (0, 40, 1920, 1040))
        self.assertEqual(result, (800, 575, 790, 465))

    def test_invalid_geometry(self):
        for value in (None, "", [1, 2, 3], [0, 0, 0, 0], [0, 0, 99999, 300], [0, True, 700, 500], [0, 0, 700.0, 500]):
            with self.subTest(value=value):
                self.assertFalse(valid_geometry(value))
        self.assertTrue(valid_geometry([-1200, 0, 790, 465]))

    def test_resize_anchors_top_left_at_workarea_edge(self):
        self.assertEqual(resize_geometry((800, 500, 790, 465), 900, 500, (0, 0, 1920, 1040), (690, 380)),
                         (800, 500, 1120, 540))

    def test_resize_clamps_minimum(self):
        self.assertEqual(resize_geometry((100, 100, 790, 465), -800, -600, (0, 0, 1920, 1040), (690, 380)),
                         (100, 100, 690, 380))

    def test_resize_negative_screen(self):
        self.assertEqual(resize_geometry((-1500, 80, 790, 465), 200, 100, (-1920, 0, 0, 1040), (690, 380)),
                         (-1500, 80, 990, 565))

    def test_maximize_uses_taskbar_workarea(self):
        self.assertEqual(workarea_geometry((-1920, 40, 0, 1080)), (-1920, 40, 1920, 1040))
