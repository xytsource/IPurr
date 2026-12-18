import json
import random
import unittest
from dataclasses import replace
from ipurr.model import (ALL, FAVORITES, MAX_GROUPS, MAX_RECORDS, Group, Record, State,
                         Session, ValidationError, merge_states, normalize_host, normalize_port)


class ValidationTests(unittest.TestCase):
    def test_ipv4(self):
        for value in ("0.0.0.0", "127.0.0.1", "192.0.2.1", "255.255.255.255"):
            with self.subTest(value=value):
                self.assertEqual(normalize_host(" " + value + " "), value)

    def test_ipv6(self):
        for value, expected in (("2001:0DB8:0:0:0:0:0:1", "2001:db8::1"),
                                ("[2001:db8::1]", "2001:db8::1"), ("::1", "::1"),
                                ("::ffff:192.0.2.1", "::ffff:192.0.2.1"), ("::ffff:c000:201", "::ffff:192.0.2.1")):
            with self.subTest(value=value):
                self.assertEqual(normalize_host(value), expected)

    def test_invalid_hosts(self):
        for value in ("", "localhost", "example.com", "192.168.1", "256.0.0.1",
                      "192.168.001.1", "http://192.0.2.1", "192.0.2.1:80", "user@192.0.2.1",
                      "192.0.2.1/path", "192.0.2.1#x", "192.0.2.1?x", "fe80::1%12",
                      "192.0.2.1\n@198.51.100.2", "javascript:alert(1)", "[::1", "::1]",
                      "192.0.2.4\x00", "192.0.2.4;calc", None, 123):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                normalize_host(value)

    def test_port_boundaries(self):
        for value, expected in ((1, 1), (65535, 65535), (" 00443 ", 443), ("", 80), (80, 80)):
            with self.subTest(value=value):
                self.assertEqual(normalize_port(value), expected)
        self.assertEqual(normalize_port("", "https"), 443)

    def test_invalid_ports(self):
        for value in (0, -1, 65536, True, 1.0, None, "−1", "1.0", "1e2", "１２", "٧", "123456", "80/path"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                normalize_port(value)

    def test_urls(self):
        g = Group.create("General")
        r = Record.create(g.id, "Equipo", "192.0.2.3", 8001, "http")
        self.assertEqual(r.url, "http://192.0.2.3:8001")
        self.assertEqual(r.address, "192.0.2.3:8001")
        r = Record.create(g.id, "Equipo", "[2001:db8::1]", "", "https")
        self.assertEqual(r.url, "https://[2001:db8::1]:443")
        self.assertEqual(r.address, "[2001:db8::1]:443")

    def test_invalid_fields(self):
        g = Group.create("General")
        for name, note, protocol in (("", "", "http"), ("a"*81, "", "http"),
                                     ("a", "b"*501, "http"), ("a\x00", "", "http"),
                                     ("a", "b\nc", "http"), ("a", "", "file"),
                                     ("a", "", "javascript"), ("a", "", None)):
            with self.subTest(name=name[:10]), self.assertRaises(ValidationError):
                Record.create(g.id, name, "192.0.2.1", 80, protocol, note)

    def test_unicode_fields(self):
        r = Record.create(Group.create("Red").id, "Cámara ñ 🐱", "192.0.2.1", 80, note="Área exterior – acceso")
        self.assertEqual(r.name, "Cámara ñ 🐱")
        self.assertEqual(r.note, "Área exterior – acceso")


class StateTests(unittest.TestCase):
    def setUp(self):
        self.state = State.empty()
        self.group = self.state.groups[0].id
        self.state, self.other = self.state.add_group("CCTV")
        self.record = Record.create(self.group, "NVR Principal", "192.0.2.10", 80, note="Acceso web")
        self.state = self.state.upsert(self.record)

    def test_add_edit(self):
        edit = replace(self.record, name="Nuevo")
        state = self.state.upsert(edit)
        self.assertEqual(state.record(self.record.id).name, "Nuevo")
        self.assertEqual(len(state.records), 1)
        self.assertEqual(self.state.record(self.record.id).name, "NVR Principal")

    def test_duplicate_warning(self):
        duplicate = Record.create(self.other, "Duplicado", self.record.host, self.record.port)
        with self.assertRaises(ValidationError):
            self.state.upsert(duplicate)
        self.assertEqual(len(self.state.upsert(duplicate, True).records), 2)

    def test_existing_duplicate_can_edit(self):
        duplicate = Record.create(self.other, "Duplicado", self.record.host, self.record.port)
        state = self.state.upsert(duplicate, True)
        self.assertEqual(state.upsert(replace(duplicate, note="changed")).record(duplicate.id).note, "changed")

    def test_different_port_or_protocol(self):
        self.state = self.state.upsert(Record.create(self.group, "Otro", self.record.host, 81))
        self.state = self.state.upsert(Record.create(self.group, "HTTPS", self.record.host, 80, "https"))
        self.assertEqual(len(self.state.records), 3)

    def test_move_preserves_data(self):
        moved = self.state.move(self.record.id, self.other).record(self.record.id)
        self.assertEqual(moved, replace(self.record, group=self.other))

    def test_move_missing_group(self):
        with self.assertRaises(ValidationError):
            self.state.move(self.record.id, Group.create("Missing").id)

    def test_delete_record(self):
        self.assertEqual(self.state.delete(self.record.id).records, ())
        self.assertEqual(len(self.state.records), 1)

    def test_favorites(self):
        state = self.state.favorite(self.record.id)
        self.assertEqual(state.visible(FAVORITES), (replace(self.record, favorite=True),))
        self.assertEqual(state.favorite(self.record.id).visible(FAVORITES), ())

    def test_search_tokens(self):
        self.assertEqual(self.state.visible(ALL, "nvr 192.0.2"), (self.record,))
        self.assertEqual(self.state.visible(ALL, "ACCESO WEB"), (self.record,))
        self.assertEqual(self.state.visible(ALL, "http 80"), (self.record,))
        self.assertEqual(self.state.visible(self.other, "nvr"), ())
        self.assertEqual(self.state.visible(ALL, "absent"), ())

    def test_sort_numeric(self):
        later = Record.create(self.group, "Earlier name", "192.0.2.2", 9)
        state = self.state.upsert(later)
        self.assertEqual(state.visible(ALL, sort_key="host"), (later, self.record))
        self.assertEqual(state.visible(ALL, sort_key="port", descending=True), (self.record, later))

    def test_sort_mixed_ip_families(self):
        r = Record.create(self.group, "IPv6", "::1", 80)
        state = self.state.upsert(r)
        self.assertEqual(state.visible(ALL, sort_key="host"), (self.record, r))

    def test_group_casefold_unique(self):
        with self.assertRaises(ValidationError):
            self.state.add_group(" cctv ")
        with self.assertRaises(ValidationError):
            self.state.rename_group(self.group, "CCTV")

    def test_group_reorder_boundary(self):
        reordered = self.state.reorder_group(self.other, -1)
        self.assertEqual(reordered.groups[0].id, self.other)
        self.assertEqual(reordered.reorder_group(self.other, -1), reordered)

    def test_group_delete_with_records(self):
        with self.assertRaises(ValidationError):
            self.state.delete_group(self.group)
        updated = self.state.delete_group(self.group, self.other)
        self.assertEqual(updated.record(self.record.id).group, self.other)
        self.assertEqual(len(updated.groups), 1)

    def test_last_group_protection(self):
        state = self.state.delete_group(self.other)
        with self.assertRaises(ValidationError):
            state.delete_group(self.group, self.group)

    def test_round_trip(self):
        self.assertEqual(State.from_bytes(self.state.to_bytes()), self.state)

    def test_schema_corruption(self):
        data = json.loads(self.state.to_bytes())
        cases = [
            {**data, "version": 2}, {**data, "version": True}, {**data, "groups": []},
            {**data, "records": data["records"] * 2}, {**data, "groups": data["groups"] * 2},
            {**data, "records": [{**data["records"][0], "group": "f"*32}]},
            {**data, "records": [{**data["records"][0], "host": "not ip"}]},
            {**data, "records": [{**data["records"][0], "favorite": "yes"}]},
            {**data, "records": [{**data["records"][0], "port": False}]},
        ]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValidationError):
                State.from_bytes(json.dumps(case).encode())

    def test_unreadable_json(self):
        for raw in (b"", b"[]", b"{", b"null", b"\xff", b"1"*6000, b"["*3000 + b"]"*3000):
            with self.subTest(length=len(raw)), self.assertRaises(ValidationError):
                State.from_bytes(raw)

    def test_session_undo(self):
        writes = []
        session = Session(self.state, writes.append)
        self.assertTrue(session.commit(self.state.delete(self.record.id)))
        self.assertTrue(session.undo())
        self.assertEqual(session.state, self.state)
        self.assertEqual(len(writes), 2)
        self.assertFalse(session.undo())

    def test_save_failure_no_mutation(self):
        def fail(state):
            raise OSError("disk")
        session = Session(self.state, fail)
        with self.assertRaises(OSError):
            session.commit(self.state.delete(self.record.id))
        self.assertEqual(session.state, self.state)
        self.assertIsNone(session.previous)

    def test_undo_failure_preserves_history(self):
        session = Session(self.state, lambda state: None)
        updated = self.state.delete(self.record.id)
        session.commit(updated)
        def fail(state):
            raise OSError("disk")
        session.save = fail
        with self.assertRaises(OSError):
            session.undo()
        self.assertEqual(session.state, updated)
        self.assertEqual(session.previous, self.state)

    def test_merge_identical(self):
        state, counts = merge_states(self.state, self.state)
        self.assertEqual(state, self.state)
        self.assertEqual(counts, (0, 0, 1))

    def test_merge_new_group_records_preserved(self):
        incoming = State.empty()
        incoming, group = incoming.add_group("Other")
        item = Record.create(group, "Imported", "2001:db8::1", 443, "https", "note", True)
        incoming = incoming.upsert(item)
        merged, counts = merge_states(self.state, incoming)
        self.assertEqual(counts, (1, 1, 0))
        found = merged.records[-1]
        self.assertEqual(found.url, item.url)
        self.assertTrue(found.favorite)
        self.assertEqual(merged.group(found.group).name, "Other")

    def test_group_limit(self):
        groups = tuple(Group.create(str(i)) for i in range(MAX_GROUPS))
        state = State(groups)
        with self.assertRaises(ValidationError):
            state.add_group("overflow")

    def test_10k_records(self):
        records = tuple(Record.create(self.group, f"Device {i}", f"10.{i//256}.{i%256}.1", 80) for i in range(MAX_RECORDS))
        state = State(self.state.groups, records)
        self.assertEqual(len(state.visible(ALL)), MAX_RECORDS)
        self.assertEqual(len(state.visible(ALL, "Device 9999")), 1)
        self.assertEqual(State.from_bytes(state.to_bytes()), state)
        with self.assertRaises(ValidationError):
            state.upsert(Record.create(self.group, "overflow", "192.0.2.99", 80))

    def test_random_operations_round_trip(self):
        rng = random.Random(17)
        state = self.state
        for i in range(300):
            action = rng.randrange(4)
            if not state.records or action == 0:
                record = Record.create(rng.choice(state.groups).id, f"Device {i}", f"10.0.{i//256}.{i%256}", 80)
                state = state.upsert(record)
            else:
                record = rng.choice(state.records)
                if action == 1:
                    state = state.delete(record.id)
                elif action == 2:
                    state = state.move(record.id, rng.choice(state.groups).id)
                else:
                    state = state.favorite(record.id)
            self.assertEqual(State.from_bytes(state.to_bytes()), state)
