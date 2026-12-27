"""ECH0's welcome flag (domain/welcome_flag.py; nix.guide v1 welcome.get and welcome.set): shown once on this
computer, decided at its first read by the «in use» rule.

Ported from ECH0's core (tests/test_kernel_welcome.py, 0.35.0). The tests of app/system_contract.py's and
app/http.py's wiring became test_welcome_contract.py (the operations under the harness, with fake peers).
"""

import json
import threading

import pytest

from backend.domain import welcome_flag as welcome


@pytest.fixture(autouse=True)
def fresh_run():
    welcome.forget_undecided()
    yield
    welcome.forget_undecided()


def test_the_rule_an_ai_client_a_soul_tools_or_memories_mean_in_use():
    no = lambda: False  # noqa: E731
    assert not welcome.in_use(no, no, no, lambda: 0)
    assert welcome.in_use(lambda: True, no, no, lambda: 0)
    assert welcome.in_use(no, lambda: True, no, lambda: 0)
    assert welcome.in_use(no, no, lambda: True, lambda: 0)
    assert welcome.in_use(no, no, no, lambda: 3)

    def broken():
        raise OSError("no memory")

    assert not welcome.in_use(no, no, no, broken)  # without memory it is not known: it does not count


def test_a_fresh_computer_has_not_seen_it_and_one_in_use_has(tmp_path):
    assert welcome.state(tmp_path / "new", lambda: False) == {"shown": False, "reason": None}
    assert welcome.state(tmp_path / "used", lambda: True) == {"shown": True, "reason": "in_use"}


def test_the_first_read_decides_and_later_ones_only_read(tmp_path):
    asked = []
    decide = lambda: asked.append(1) or False  # noqa: E731
    welcome.state(tmp_path, decide)
    welcome.state(tmp_path, lambda: True)
    assert asked == [1] and welcome.state(tmp_path, lambda: True)["shown"] is False
    assert welcome.mark_shown(tmp_path) == {"shown": True, "reason": None}
    assert welcome.state(tmp_path, lambda: False) == {"shown": True, "reason": None}
    saved = json.loads((tmp_path / ".core" / "welcome.json").read_text())
    assert saved["shown"] is True and saved["at"]
    assert (tmp_path / ".core" / "welcome.json").stat().st_mode & 0o077 == 0


def test_a_file_that_cannot_be_read_counts_as_shown(tmp_path):
    (tmp_path / ".core").mkdir()
    (tmp_path / ".core" / "welcome.json").write_text("{not json")
    assert welcome.state(tmp_path, lambda: False) == {"shown": True, "reason": None}


@pytest.mark.parametrize("writers", [8])
def test_many_threads_deciding_at_once_write_one_answer(tmp_path, writers):
    answers = []
    threads = [threading.Thread(target=lambda i=i: answers.append(welcome.state(tmp_path, lambda: i % 2 == 0)))
               for i in range(writers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len({json.dumps(a, sort_keys=True) for a in answers}) == 1


def test_a_rule_that_cannot_tell_decides_nothing_and_the_next_start_decides_again(tmp_path):
    # Someone who already used ECH0 must never get the welcome because a read failed: nothing is written, the
    # welcome is not shown in this run, and the next start asks the rule again.
    asked = []

    def unknown():
        asked.append(1)
        raise welcome.NotKnown("the memory cannot be read")

    assert welcome.state(tmp_path, unknown) == {"shown": True, "reason": None}
    assert not (tmp_path / ".core" / "welcome.json").exists()
    assert welcome.state(tmp_path, unknown) == {"shown": True, "reason": None} and asked == [1]  # this run: not again
    welcome.forget_undecided()  # the next start
    assert welcome.state(tmp_path, lambda: True) == {"shown": True, "reason": "in_use"}
    assert json.loads((tmp_path / ".core" / "welcome.json").read_text())["reason"] == "in_use"


def test_while_plugins_start_a_rule_that_cannot_tell_is_not_decided_yet(tmp_path):
    def unknown():
        raise welcome.NotKnown("Memoria is starting")

    with pytest.raises(welcome.NotKnown):
        welcome.state(tmp_path, unknown, starting=lambda: True)
    assert not (tmp_path / ".core" / "welcome.json").exists()
    # A moment later, once it is up, the first read decides.
    assert welcome.state(tmp_path, lambda: False, starting=lambda: True) == {"shown": False, "reason": None}
