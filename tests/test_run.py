from mycue.app import App, ClockPage
from mycue.device import Nexus
from mycue.run import run


class Dev:
    def __init__(self, fail_read=False):
        self.writes, self.fail_read = 0, fail_read

    def write(self, data):
        self.writes += 1
        return len(data)

    def read(self, size, timeout):
        if self.fail_read:
            raise OSError("read error")
        return []

    def close(self):
        pass


def test_run_exits_on_read_error():
    dev = Dev(fail_read=True)
    run(Nexus(dev), App([ClockPage()]))
    assert dev.writes == 0  # the failed read ends it before anything is drawn


def test_run_exits_when_unplugged(monkeypatch):
    monkeypatch.setattr(Nexus, "connected", staticmethod(lambda: False))
    run(Nexus(Dev()), App([ClockPage()]), check_every=0)


def test_run_pushes_first_frame_then_exits(monkeypatch):
    monkeypatch.setattr(Nexus, "connected", staticmethod(lambda: False))
    dev = Dev()
    run(Nexus(dev), App([ClockPage()]), check_every=0)
    assert dev.writes > 0


def test_exit_now_and_run_exit(monkeypatch):
    import sys

    import mycue as mc

    run_mod = sys.modules["mycue.run"]

    codes = []
    monkeypatch.setattr(run_mod.os, "_exit", codes.append)
    run_mod.exit_now(3)
    monkeypatch.setattr(run_mod, "serve", lambda app, **kw: 2)
    ui = mc.Display()
    assert ui.run() == 2 and codes == [3]
    ui.run(exit=True)
    assert codes == [3, 2]


def test_new_data_redraws_at_once(monkeypatch):
    import mycue as mc
    from mycue import poll
    from mycue.device import PAYLOAD_SIZE

    frames = -(-(640 * 48 * 4) // PAYLOAD_SIZE)
    src = poll.Poller("x", lambda: 2, interval=60)
    src.value = 1
    ui = mc.Display()
    with ui.tab("t"):
        ui.stat("A", lambda: src.value)

    class Feed(Dev):
        reads = 0

        def read(self, size, timeout):
            self.reads += 1
            if self.reads == 2:
                src.poll_once()  # a source thread finishing, well inside the idle second
            if self.reads == 3:
                raise OSError("done")
            return []

    monkeypatch.setattr(Nexus, "connected", staticmethod(lambda: True))  # device or not
    poll.updated.clear()
    dev = Feed()
    run(Nexus(dev), ui.app)
    assert dev.writes == 2 * frames  # the first frame, then the new value
