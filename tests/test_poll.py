import logging

from mycue.poll import Poller


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


def test_poller_keeps_value_and_marks_stale():
    clock = Clock()
    p = Poller("x", lambda: 42, interval=10, clock=clock)
    assert p.stale()
    p.poll_once()
    assert p.value == 42 and p.error is None and not p.stale()
    clock.t += 100
    assert p.stale()


def test_poller_records_errors_logs_and_keeps_last_value(caplog):
    calls = iter([1])

    def fetch():
        return next(calls)

    p = Poller("x", fetch, interval=10)
    p.poll_once()
    with caplog.at_level(logging.WARNING, logger="mycue.poll"):
        p.poll_once()
    assert p.value == 1 and "StopIteration" in p.error
    assert "x poll failed" in caplog.text


def test_poller_waits_retry_while_failing():
    p = Poller("x", lambda: 1 / 0, interval=10, retry=600)
    assert p.wait() == 10
    p.poll_once()
    assert p.wait() == 600


def test_a_subprocess_timeout_is_one_log_line(caplog):
    import subprocess

    from mycue.poll import Poller

    def slow():
        raise subprocess.TimeoutExpired(["ssh"], 20)

    p = Poller("host", slow, 10)
    p.poll_once()
    (rec,) = caplog.records
    assert "timed out" in rec.getMessage() and rec.exc_info is None
