"""SEAMS 16:41: the test root's fence is up (conftest.py `no_desktop`): a test that tried to open, reveal or capture
something gets an error, and every process a test starts sees ECH0_NO_DESKTOP=1. This plugin itself opens nothing
on the desktop (no `open`, `osascript`, browser or capture in its backend)."""

import os
import subprocess
import webbrowser

import pytest


def test_the_desktop_fence_is_up():
    assert os.environ.get("ECH0_NO_DESKTOP") == "1"
    for argv in (["open", "-R", "/"], ["/usr/bin/osascript", "-e", "beep"], ["screencapture", "-x", "/dev/null"]):
        with pytest.raises(PermissionError):
            subprocess.run(argv, check=False)
    with pytest.raises(PermissionError):
        subprocess.run("open /", shell=False, check=False)
    with pytest.raises(PermissionError):
        webbrowser.open("https://example.com")
