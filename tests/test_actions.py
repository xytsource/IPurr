import unittest
from unittest.mock import MagicMock, patch
from ipurr.model import Record, Session, State
from ipurr.ui import App


class ActionTests(unittest.TestCase):
    def setUp(self):
        state = State.empty()
        self.group = state.groups[0].id
        state, self.destination = state.add_group("Other")
        self.record = Record.create(self.group, "Test", "192.0.2.1", 8080)
        state = state.upsert(self.record)
        self.app = App.__new__(App)
        self.app.session = Session(state, MagicMock())
        self.app.ask = MagicMock(return_value=False)
        self.app.choose_group = MagicMock(return_value=None)
        self.app.commit = MagicMock()
        self.app.t = MagicMock(side_effect=lambda key, **kwargs: key)
        self.app.set_status = MagicMock()
        self.app.celebrate = MagicMock()
        self.app.root = MagicMock()
        self.app.show_error = MagicMock()

    def test_cancel_record_delete(self):
        self.app.delete_record(self.record.id)
        self.app.ask.assert_called_once()
        self.app.commit.assert_not_called()

    def test_confirm_record_delete(self):
        self.app.ask.return_value = True
        self.app.delete_record(self.record.id)
        self.app.commit.assert_called_once()
        self.assertEqual(self.app.commit.call_args.args[0].records, ())

    def test_cancel_move(self):
        self.app.move_record(self.record.id)
        self.app.commit.assert_not_called()

    def test_confirm_move(self):
        self.app.choose_group.return_value = self.destination
        self.app.move_record(self.record.id)
        updated = self.app.commit.call_args.args[0]
        self.assertEqual(updated.record(self.record.id).group, self.destination)

    def test_nonempty_group_delete_cancellation(self):
        self.app.delete_group(self.group)
        self.app.choose_group.assert_called_once()
        self.app.commit.assert_not_called()

    def test_nonempty_group_delete_moves(self):
        self.app.choose_group.return_value = self.destination
        self.app.delete_group(self.group)
        updated = self.app.commit.call_args.args[0]
        self.assertEqual(updated.record(self.record.id).group, self.destination)
        self.assertEqual(len(updated.groups), 1)

    def test_cancel_empty_group_delete(self):
        self.app.delete_group(self.destination)
        self.app.commit.assert_not_called()

    def test_copy_address(self):
        self.app.copy_record(self.record.id, False)
        self.app.root.clipboard_append.assert_called_once_with("192.0.2.1")

    def test_copy_url(self):
        self.app.copy_record(self.record.id, True)
        self.app.root.clipboard_append.assert_called_once_with("http://192.0.2.1:8080")

    @patch("ipurr.ui.webbrowser.open", return_value=True)
    @patch("ipurr.ui.sys.platform", "linux")
    def test_only_generated_url_opened(self, opener):
        self.app.open_record(self.record.id)
        opener.assert_called_once_with("http://192.0.2.1:8080")

    @patch("ipurr.ui.webbrowser.open", return_value=False)
    @patch("ipurr.ui.sys.platform", "linux")
    def test_browser_failure_reports(self, opener):
        self.app.open_record(self.record.id)
        self.app.show_error.assert_called_once()
        self.app.set_status.assert_not_called()
