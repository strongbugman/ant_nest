import asyncio
import os
import signal
import subprocess
import sys
import textwrap
from unittest import mock

import pytest
from IPython.core.async_helpers import get_asyncio_loop

from ant_nest import _settings_example, cli
from ant_nest.ant import CliAnt
from ant_nest.cli import get_ants


def test_cli_get_ants():
    ants = get_ants(["ant_nest", "tests"])
    assert CliAnt is next(iter(ants.values()))


def test_cli_version(capsys):
    with pytest.raises(SystemExit):
        cli.main(["-v"])
    assert capsys.readouterr().out.strip()


def test_cli_without_settings():
    with pytest.raises(SystemExit):
        cli.main(["-l"])


def test_cli_url(http_requests, monkeypatch):
    ants = []

    class RecordAnt(CliAnt):
        def __init__(self):
            super().__init__()
            ants.append(self)

    def embed(**kwargs):
        # the client is still usable in the shell`s loop
        loop = get_asyncio_loop()
        loop.run_until_complete(ants[0].request("http://test.com/2"))
        loop.run_until_complete(ants[0].close())

    monkeypatch.setattr(cli, "CliAnt", RecordAnt)
    with pytest.raises(SystemExit), mock.patch("IPython.embed", side_effect=embed):
        cli.main(["-u", "http://test.com/1"])
    assert [r.url.path for r in http_requests] == ["/1", "/2"]


def test_cli_project(tmp_path):
    project = tmp_path / "project"
    with pytest.raises(SystemExit):
        cli.main(["-p", str(project)])
    assert (project / "ants").is_dir()
    assert (project / "settings.py").is_file()


def test_cli(monkeypatch, capsys):
    # mock settings.py import
    monkeypatch.setitem(sys.modules, "settings", _settings_example)

    monkeypatch.setattr(_settings_example, "ANT_PACKAGES", ["NoAnts"])
    with pytest.raises(ModuleNotFoundError):  # can`t import NoAnts
        cli.main(["-l"])

    monkeypatch.setattr(_settings_example, "ANT_PACKAGES", ["ant_nest.items"])
    with pytest.raises(SystemExit):  # no ants can be found
        cli.main(["-l"])

    monkeypatch.setattr(_settings_example, "ANT_PACKAGES", ["tests"])
    capsys.readouterr()
    cli.main(["-l"])
    assert "tests.test_cli.CliAnt" in capsys.readouterr().out

    with pytest.raises(SystemExit):  # FakeAnt not exist
        cli.main(["-a", "FakeAnt"])

    cli.main(["-a", "tests.test_cli.CliAnt"])


@pytest.mark.parametrize("signal_count", [1, 2])
def test_cli_shutdown(tmp_path, signal_count):
    """Wait running tasks by one signal, cancel them by two"""
    (tmp_path / "settings.py").write_text(
        textwrap.dedent(
            """
            ANT_PACKAGES = ["ants"]
            HTTPX_CONFIG = {}
            POOL_CONFIG = {}
            REPORTER = {}
            """
        )
    )
    (tmp_path / "ants.py").write_text(
        textwrap.dedent(
            """
            import asyncio
            from ant_nest.ant import Ant

            class SlowAnt(Ant):
                async def run(self):
                    self.pool.spawn(self.work())

                async def work(self):
                    print("started", flush=True)
                    await asyncio.sleep(2)
                    print("finished", flush=True)
            """
        )
    )
    process = subprocess.Popen(
        [sys.executable, "-u", "-m", "ant_nest.cli", "-a", "ants.SlowAnt"],
        cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": os.getcwd()},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout.readline() == "started\n"
        process.send_signal(signal.SIGINT)
        # the unbuffered output keeps this line ahead of the second signal
        assert process.stdout.readline().startswith("Graceful shutdown")
        if signal_count == 2:
            process.send_signal(signal.SIGINT)
        out, err = process.communicate(timeout=20)
    finally:
        process.kill()
    assert process.returncode == 0
    assert "AttributeError" not in err
    assert ("finished" in out) is (signal_count == 1)
    assert ("shutdown immediately" in out) is (signal_count == 2)


def test_settings_example_import():
    """Importing settings must not need an event loop"""
    env = {**os.environ, "ANT_ENV": "production"}
    code = textwrap.dedent(
        """
        import logging
        from ant_nest import ant
        from ant_nest.exceptions import Dropped
        for error in (Dropped, OSError):
            try:
                raise error("message of " + error.__name__)
            except Exception:
                logging.getLogger("child").exception("failed")
        """
    )
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-W", "error::DeprecationWarning:ant_nest", "-c", code],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "message of OSError" in result.stderr
    assert "message of Dropped" not in result.stderr


def test_run_ants_creates_ants_in_loop():
    loops = []

    class TestAnt(CliAnt):
        def __init__(self):
            super().__init__()
            loops.append(asyncio.get_running_loop())

    asyncio.run(cli.run_ants([TestAnt]))
    assert len(loops) == 1
