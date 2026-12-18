import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

from IPurr import startup_test

from ipurr.i18n import tr
from ipurr.ui import App


class TableBridge:
    heading = ttk.Treeview.heading
    column = ttk.Treeview.column

    def __init__(self):
        self.interpreter = tk.Tcl()
        self.tk = self.interpreter.tk
        self._w = "ipurr_test_table"
        self.calls = []
        self.callbacks = {}
        self.master = SimpleNamespace(register=self.register)
        self._substitute = None
        self.tk.createcommand("ipurr_record_options", self.record)
        self.interpreter.eval("""
            proc ipurr_test_table {operation column args} {
                if {[llength $args] % 2 != 0} {
                    error [format {value for "%s" missing} [lindex $args end]]
                }
                ipurr_record_options $operation $column {*}$args
                return {}
            }
        """)

    def register(self, callback, substitute):
        name = "callback" + str(len(self.callbacks))
        self.callbacks[name] = callback
        return name

    def record(self, operation, column, *args):
        self.calls.append((operation, column, dict(zip(args[::2], args[1::2]))))
        return ""


class StartupTests(unittest.TestCase):
    def test_tcl_reproduces_missing_heading_value(self):
        tree = TableBridge()
        with self.assertRaisesRegex(tk.TclError, 'value for "-command" missing'):
            tree.heading("actions", text="", anchor="center", command=None)

    def test_all_headings_tcl_arguments_are_valid(self):
        for lang in ("es", "en"):
            with self.subTest(lang=lang):
                tree = TableBridge()
                sorted_columns = []
                app = App.__new__(App)
                app.tree = tree
                app.t = lambda key: tr(lang, key)
                app.px = lambda value: value
                app.fonts = {"heading": SimpleNamespace(measure=lambda label: len(label) * 7)}
                app.sort = sorted_columns.append
                app.configure_table_columns()
                headers = {column: options for operation, column, options in tree.calls if operation == "heading"}
                columns = {column: options for operation, column, options in tree.calls if operation == "column"}
                self.assertEqual(len(headers), 7)
                self.assertEqual(set(columns), set(headers))
                self.assertEqual(headers["name"]["-text"], tr(lang, "name"))
                self.assertGreaterEqual(int(columns["port"]["-width"]), len(tr(lang, "port")) * 7 + 20)
                self.assertGreaterEqual(int(columns["port"]["-minwidth"]), len(tr(lang, "port")) * 7 + 20)
                for key in ("favorite", "name", "host", "port", "note"):
                    tree.callbacks[headers[key]["-command"]]()
                self.assertEqual(sorted_columns, ["favorite", "name", "host", "port", "note"])
                for key in ("actions", "go"):
                    self.assertNotIn("-command", headers[key])

    def test_failed_startup_writes_report_and_returns_failure(self):
        with TemporaryDirectory() as directory:
            report = Path(directory) / "startup.log"
            with patch("IPurr.tk.Tk", side_effect=tk.TclError("simulated startup failure")):
                self.assertEqual(startup_test(report), 1)
            self.assertTrue(report.read_text(encoding="utf-8").startswith("FAIL\n"))
            self.assertIn("simulated startup failure", report.read_text(encoding="utf-8"))

    def test_port_heading_expands_with_font_measurement(self):
        tree = TableBridge()
        app = App.__new__(App)
        app.tree = tree
        app.t = lambda key: tr("es", key)
        app.px = lambda value: round(value * 1.5)
        app.fonts = {"heading": SimpleNamespace(measure=lambda label: 110 if label == "Puerto" else len(label) * 9)}
        app.sort = lambda column: None
        app.configure_table_columns()
        port = next(options for operation, column, options in tree.calls if operation == "column" and column == "port")
        self.assertGreaterEqual(int(port["-width"]), 140)
        self.assertGreaterEqual(int(port["-minwidth"]), 140)
