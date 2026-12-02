from mycue.device import (
    FRAME_BYTES,
    PACKET_SIZE,
    PAYLOAD_SIZE,
    GestureTracker,
    Nexus,
    TouchReport,
    classify,
    frame_packets,
    parse_touch,
    to_bgra,
)


def test_frame_packets_cover_frame_with_headers():
    frame = bytes(range(256)) * (FRAME_BYTES // 256)
    packets = list(frame_packets(frame))
    assert len(packets) == -(-FRAME_BYTES // PAYLOAD_SIZE)
    assert all(len(p) == PACKET_SIZE for p in packets)
    assert [p[4] for p in packets[:3]] == [0, 1, 2]
    assert all(p[3] == 0 for p in packets[:-1]) and packets[-1][3] == 1
    tail = FRAME_BYTES % PAYLOAD_SIZE
    assert packets[-1][6] | (packets[-1][7] << 8) == tail
    payload = b"".join(p[8 : 8 + (p[6] | p[7] << 8)] for p in packets)
    assert payload == frame


def test_frame_packets_rejects_wrong_size():
    import pytest

    with pytest.raises(ValueError):
        list(frame_packets(b"\x00" * 10))


def test_parse_touch():
    assert parse_touch(bytes([1, 2, 0x21, 0, 0, 1, 0x10, 0x02, 0, 0])) == TouchReport(True, 0x210)
    assert parse_touch(bytes([1, 2, 0x21, 0, 0, 0, 0, 0])) == TouchReport(False, 0)
    assert parse_touch(bytes([9, 9, 9, 0, 0, 0, 0, 0])) is None
    assert parse_touch(b"\x01") is None


def test_classify():
    assert classify(100, 150).kind == "swipe_right"
    assert classify(150, 100).kind == "swipe_left" and classify(150, 100).dx == -50
    assert classify(100, 149).kind == "jitter"
    assert classify(100, 125).kind == "tap" and classify(100, 75).kind == "tap"
    assert classify(100, 126).kind == "jitter"


def test_tracker_emits_on_release_only():
    t = GestureTracker()
    assert t.feed(TouchReport(False, 0)) is None
    assert t.feed(TouchReport(True, 50)) is None
    assert t.feed(TouchReport(True, 400)) is None
    g = t.feed(TouchReport(False, 0))
    assert g.kind == "swipe_right" and g.x == 50
    assert t.feed(TouchReport(False, 0)) is None


class FakeDev:
    def __init__(self, reads=()):
        self.writes, self.features, self.reads = [], [], list(reads)

    def write(self, data):
        self.writes.append(bytes(data))
        return len(data)

    def send_feature_report(self, data):
        self.features.append(bytes(data))

    def read(self, size, timeout):
        return self.reads.pop(0) if self.reads else []

    def close(self):
        pass


def test_nexus_commands():
    dev = FakeDev()
    n = Nexus(dev)
    n.set_brightness(40)
    n.blank()
    n.show(b"\x00" * FRAME_BYTES)
    assert dev.features == [bytes([3, 1, 40]), bytes([3, 4])]
    assert len(dev.writes) == len(list(frame_packets(b"\x00" * FRAME_BYTES)))


def report(down, x):
    return [1, 2, 0x21, 0, 0, 1 if down else 0, x & 0xFF, x >> 8]


def test_nexus_poll_drains_queue_and_reports_drag():
    n = Nexus(FakeDev([report(True, 300), report(True, 280), report(True, 240)]))
    t = n.poll()
    assert t.gestures == [] and t.drag == -60
    n._dev.reads = [report(True, 230), report(False, 0), [9, 9]]
    t = n.poll()
    assert [g.kind for g in t.gestures] == ["swipe_left"] and t.gestures[0].dx == -70
    assert t.drag is None and n._dev.reads == []
    assert n.poll().gestures == []


def test_nexus_poll_tap():
    n = Nexus(FakeDev([report(True, 30), report(False, 0)]))
    assert [g.kind for g in n.poll().gestures] == ["tap"]


def test_tracker_drag():
    t = GestureTracker()
    assert t.drag is None
    t.feed(TouchReport(True, 100))
    t.feed(TouchReport(True, 160))
    assert t.drag == 60
    t.feed(TouchReport(False, 0))
    assert t.drag is None


def test_show_sends_blue_first():
    assert to_bgra(bytes([1, 2, 3, 4, 5, 6, 7, 8])) == bytes([3, 2, 1, 4, 7, 6, 5, 8])
    dev = FakeDev()
    Nexus(dev).show(bytes([255, 0, 0, 255]) * (FRAME_BYTES // 4))
    assert dev.writes[0][8:16] == bytes([0, 0, 255, 255]) * 2  # red, sent as B, G, R, A
