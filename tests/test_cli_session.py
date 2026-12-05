"""Things that can spoil a session before a note is played: a second instance, a helper that
never starts or prints something unexpected, and a half-typed line in the terminal."""

import os
import pty
import select
import signal
import subprocess
import sys
import textwrap
import threading
from types import SimpleNamespace

import pytest

from elfjamalong import cli


@pytest.fixture
def pid_file(tmp_path, monkeypatch):
    path = tmp_path / "elfjamalong.pid"
    monkeypatch.setattr(cli, "PID_FILE", path)
    return path


def _fake_helper(tmp_path, body: str):
    script = tmp_path / "helper"
    script.write_text(f"#!{sys.executable}\n" + textwrap.dedent(body))
    script.chmod(0o755)
    return script


def test_a_second_run_is_refused_while_the_first_is_alive(pid_file):
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        pid_file.write_text(str(other.pid))
        with pytest.raises(SystemExit, match="already running"):
            cli._refuse_second_instance()
    finally:
        other.kill()
        other.wait()


def test_a_stale_pid_file_does_not_block_a_new_run(pid_file):
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    pid_file.write_text(str(dead.pid))
    cli._refuse_second_instance()  # no exception
    pid_file.write_text("not a number")
    cli._refuse_second_instance()


def test_closing_leaves_another_instances_pid_file_alone(pid_file):
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        pid_file.write_text(str(other.pid))
        cli._Capturer.close(SimpleNamespace())
        assert pid_file.read_text() == str(other.pid)
        pid_file.write_text(str(os.getpid()))
        cli._Capturer.close(SimpleNamespace())
        assert not pid_file.exists()
    finally:
        other.kill()
        other.wait()


def test_helper_diagnostics_before_the_rate_are_not_fatal(tmp_path, capsys):
    helper = _fake_helper(tmp_path, """
        import sys, time
        print("some framework warning", file=sys.stderr, flush=True)
        print("channel=Live/Guitar", file=sys.stderr, flush=True)
        print("rate=48000", file=sys.stderr, flush=True)
        time.sleep(30)
    """)
    source = cli._HelperSource(helper, "", "test")
    try:
        assert source.sample_rate == 48000
        assert source.label == "Link Audio channel Live/Guitar"
        assert "some framework warning" in capsys.readouterr().err
    finally:
        source.close()
    assert source.proc.poll() is not None


def test_a_helper_that_exits_reports_why(tmp_path):
    helper = _fake_helper(tmp_path, """
        import sys
        print("no channel matching 'guitar'", file=sys.stderr)
        sys.exit(1)
    """)
    with pytest.raises(SystemExit, match="no channel matching"):
        cli._HelperSource(helper, "", "test")


def test_a_silent_helper_says_it_is_waiting_and_is_closed_on_ctrl_c(tmp_path, monkeypatch, capsys):
    helper = _fake_helper(tmp_path, "import time\ntime.sleep(30)\n")
    procs = []
    real_popen, real_wait = subprocess.Popen, cli._HelperSource._wait_for_rate
    monkeypatch.setattr(cli.subprocess, "Popen", lambda *a, **k: procs.append(real_popen(*a, **k)) or procs[-1])
    monkeypatch.setattr(cli._HelperSource, "_wait_for_rate", lambda self, name: real_wait(self, name, notice_after=0.1))
    threading.Timer(0.5, os.kill, (os.getpid(), signal.SIGINT)).start()  # the user presses Ctrl-C
    with pytest.raises(KeyboardInterrupt):
        cli._HelperSource(helper, "", "Link Audio")
    assert "Waiting for audio from Link Audio" in capsys.readouterr().out
    procs[0].wait(timeout=3)  # the helper was stopped, not left running


def test_a_half_typed_line_does_not_block_capture():
    """`select` on a terminal reports input only once a whole line is typed, so poll never blocks."""
    leader, follower = pty.openpty()
    os.write(leader, b"abc")
    assert not select.select([follower], [], [], 0.2)[0]
    os.write(leader, b"\n")
    assert select.select([follower], [], [], 0.2)[0]
