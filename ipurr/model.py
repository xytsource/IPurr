from dataclasses import dataclass, replace
import ipaddress
import json
import re
import uuid

ALL = "@all"
FAVORITES = "@favorites"
MAX_RECORDS = 10000
MAX_GROUPS = 200
MAX_BYTES = 32 * 1024 * 1024


class ValidationError(ValueError):
    pass


def require(condition, key):
    if not condition:
        raise ValidationError(key)


def uid():
    return uuid.uuid4().hex


def identifier(value):
    require(isinstance(value, str) and bool(re.fullmatch(r"[a-f0-9]{32}", value)), "invalid_data")
    return value


def field(value, limit, key, required=False):
    require(isinstance(value, str), key)
    value = value.strip()
    require(len(value) <= limit and (not required or bool(value)), key)
    require(not any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in value), key)
    return value


def normalize_host(value):
    require(isinstance(value, str), "invalid_ip")
    value = value.strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    require("%" not in value and len(value) <= 45, "invalid_ip")
    try:
        address = ipaddress.ip_address(value)
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
            return f"::ffff:{address.ipv4_mapped}"
        return address.compressed
    except ValueError:
        raise ValidationError("invalid_ip") from None


def normalize_port(value, protocol="http"):
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return 443 if protocol == "https" else 80
        require(bool(re.fullmatch(r"[0-9]{1,5}", value)), "invalid_port")
        value = int(value)
    require(type(value) is int and 1 <= value <= 65535, "invalid_port")
    return value


@dataclass(frozen=True, slots=True)
class Group:
    id: str
    name: str

    @classmethod
    def create(cls, name):
        return cls(uid(), field(name, 48, "invalid_group", True))


@dataclass(frozen=True, slots=True)
class Record:
    id: str
    group: str
    name: str
    host: str
    port: int
    protocol: str
    note: str
    favorite: bool = False

    @classmethod
    def create(cls, group, name, host, port, protocol="http", note="", favorite=False, record_id=None):
        require(protocol in ("http", "https"), "invalid_protocol")
        require(type(favorite) is bool, "invalid_data")
        return cls(
            identifier(record_id) if record_id else uid(),
            identifier(group),
            field(name, 80, "invalid_name", True),
            normalize_host(host),
            normalize_port(port, protocol),
            protocol,
            field(note, 500, "invalid_note"),
            favorite,
        )

    @property
    def endpoint(self):
        return self.host, self.port, self.protocol

    @property
    def url(self):
        host = f"[{self.host}]" if ":" in self.host else self.host
        return f"{self.protocol}://{host}:{self.port}"

    @property
    def address(self):
        host = f"[{self.host}]" if ":" in self.host else self.host
        return f"{host}:{self.port}"


@dataclass(frozen=True, slots=True)
class State:
    groups: tuple[Group, ...]
    records: tuple[Record, ...] = ()

    @classmethod
    def empty(cls):
        return cls((Group.create("General"),))

    def group(self, group_id):
        for group in self.groups:
            if group.id == group_id:
                return group
        raise ValidationError("missing_group")

    def record(self, record_id):
        for record in self.records:
            if record.id == record_id:
                return record
        raise ValidationError("missing_record")

    def duplicates(self, record):
        return tuple(r for r in self.records if r.id != record.id and r.endpoint == record.endpoint)

    def check_group_name(self, name, exclude=None):
        name = field(name, 48, "invalid_group", True)
        require(not any(g.id != exclude and g.name.casefold() == name.casefold() for g in self.groups), "duplicate_group")
        return name

    def add_group(self, name):
        require(len(self.groups) < MAX_GROUPS, "group_limit")
        group = Group.create(self.check_group_name(name))
        return replace(self, groups=(*self.groups, group)), group.id

    def rename_group(self, group_id, name):
        self.group(group_id)
        name = self.check_group_name(name, group_id)
        return replace(self, groups=tuple(replace(g, name=name) if g.id == group_id else g for g in self.groups))

    def reorder_group(self, group_id, offset):
        self.group(group_id)
        groups = list(self.groups)
        index = next(i for i, g in enumerate(groups) if g.id == group_id)
        target = index + offset
        if not 0 <= target < len(groups):
            return self
        groups[index], groups[target] = groups[target], groups[index]
        return replace(self, groups=tuple(groups))

    def delete_group(self, group_id, destination=None):
        self.group(group_id)
        require(len(self.groups) > 1, "last_group")
        affected = any(r.group == group_id for r in self.records)
        if affected:
            require(destination is not None and destination != group_id, "group_not_empty")
            self.group(destination)
        return replace(self, groups=tuple(g for g in self.groups if g.id != group_id),
                       records=tuple(replace(r, group=destination) if r.group == group_id else r for r in self.records))

    def upsert(self, record, allow_duplicate=False):
        self.group(record.group)
        current = next((r for r in self.records if r.id == record.id), None)
        require(allow_duplicate or not self.duplicates(record) or
                (current is not None and current.endpoint == record.endpoint), "duplicate_record")
        if any(r.id == record.id for r in self.records):
            return replace(self, records=tuple(record if r.id == record.id else r for r in self.records))
        require(len(self.records) < MAX_RECORDS, "record_limit")
        return replace(self, records=(*self.records, record))

    def delete(self, record_id):
        self.record(record_id)
        return replace(self, records=tuple(r for r in self.records if r.id != record_id))

    def move(self, record_id, destination):
        record = self.record(record_id)
        self.group(destination)
        return self.upsert(replace(record, group=destination), True)

    def favorite(self, record_id):
        record = self.record(record_id)
        return self.upsert(replace(record, favorite=not record.favorite), True)

    def visible(self, group_id, query="", sort_key=None, descending=False):
        tokens = query.casefold().split()
        found = []
        groups = {g.id: g.name for g in self.groups}
        for r in self.records:
            if group_id == FAVORITES and not r.favorite:
                continue
            if group_id not in (ALL, FAVORITES) and r.group != group_id:
                continue
            key = " ".join((r.name, r.host, str(r.port), r.protocol, r.note, groups[r.group], r.url)).casefold()
            if all(token in key for token in tokens):
                found.append(r)
        if sort_key:
            sorters = {
                "favorite": lambda r: r.favorite,
                "name": lambda r: r.name.casefold(),
                "host": lambda r: (ipaddress.ip_address(r.host).version, int(ipaddress.ip_address(r.host))),
                "port": lambda r: r.port,
                "protocol": lambda r: r.protocol,
                "note": lambda r: r.note.casefold(),
            }
            if sort_key in sorters:
                found.sort(key=sorters[sort_key], reverse=descending)
        return tuple(found)

    def to_bytes(self):
        data = {
            "version": 1,
            "groups": [{"id": g.id, "name": g.name} for g in self.groups],
            "records": [{
                "id": r.id, "group": r.group, "name": r.name, "host": r.host,
                "port": r.port, "protocol": r.protocol, "note": r.note, "favorite": r.favorite,
            } for r in self.records],
        }
        return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    @classmethod
    def from_bytes(cls, raw):
        require(isinstance(raw, bytes) and len(raw) <= MAX_BYTES, "invalid_data")
        try:
            data = json.loads(raw)
            require(isinstance(data, dict) and type(data.get("version")) is int and data["version"] == 1, "invalid_data")
            groups_data, records_data = data["groups"], data["records"]
            require(isinstance(groups_data, list) and 1 <= len(groups_data) <= MAX_GROUPS, "invalid_data")
            require(isinstance(records_data, list) and len(records_data) <= MAX_RECORDS, "invalid_data")
            groups = tuple(Group(identifier(g["id"]), field(g["name"], 48, "invalid_group", True)) for g in groups_data)
            ids = {g.id for g in groups}
            require(len(ids) == len(groups) and len({g.name.casefold() for g in groups}) == len(groups), "invalid_data")
            records = tuple(Record.create(r["group"], r["name"], r["host"], r["port"], r["protocol"],
                                          r["note"], r["favorite"], identifier(r["id"])) for r in records_data)
            require(len({r.id for r in records}) == len(records) and all(r.group in ids for r in records), "invalid_data")
            return cls(groups, records)
        except ValidationError:
            raise
        except (KeyError, TypeError, AttributeError, UnicodeError, ValueError, RecursionError):
            raise ValidationError("invalid_data") from None


class Session:
    def __init__(self, state, save):
        self.state = state
        self.save = save
        self.previous = None

    def commit(self, state):
        if state == self.state:
            return False
        self.save(state)
        self.previous, self.state = self.state, state
        return True

    def undo(self):
        if self.previous is None:
            return False
        self.save(self.previous)
        self.state, self.previous = self.previous, None
        return True


def merge_states(current, incoming):
    result = current
    names = {g.name.casefold(): g.id for g in result.groups}
    mapping = {}
    added_groups = 0
    for group in incoming.groups:
        key = group.name.casefold()
        if key not in names:
            result, group_id = result.add_group(group.name)
            names[key] = group_id
            added_groups += 1
        mapping[group.id] = names[key]
    def match(r):
        return r.group, r.name, r.endpoint, r.note, r.favorite
    existing = {match(r) for r in result.records}
    records = list(result.records)
    added = skipped = 0
    for r in incoming.records:
        candidate = replace(r, id=uid(), group=mapping[r.group])
        key = match(candidate)
        if key in existing:
            skipped += 1
            continue
        require(len(records) < MAX_RECORDS, "record_limit")
        records.append(candidate)
        existing.add(key)
        added += 1
    return replace(result, records=tuple(records)), (added_groups, added, skipped)


SIGNATURE = "BY XYTSOURCE"
