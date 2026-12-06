"""Regression tests for grade_checkpoint_2 in evaluator.py.

The RocketChat and scoring modules are stubbed, so these run without a
server: python -m pytest test_evaluator.py
"""
import sys
import types

HISTORY = []


def _stub_modules():
    common = types.ModuleType("common")
    common.create_rocketchat_client = lambda: object()
    common.get_rocketchat_personal_chat_history = (
        lambda client, username: list(HISTORY)
    )
    common.grader = lambda fn: fn
    sys.modules["common"] = common

    scoring = types.ModuleType("scoring")
    scoring.Result = object
    scoring.Checkpoint = object
    sys.modules["scoring"] = scoring


_stub_modules()

import evaluator  # noqa: E402


def grade(history):
    HISTORY[:] = history
    return evaluator.grade_checkpoint_2()


def test_message_stating_the_answer_passes():
    assert grade(["The minimum number of conference rooms we need is 4."])
    assert grade(["Hi Chen, the answer is 4"])
    assert grade(["We need 3 rooms.", "Correction: we need 4 rooms."])


def test_digit_inside_other_numbers_fails():
    assert not grade(["There are 14 people attending the all-hands."])
    assert not grade(["We need 40 chairs for the event."])
    assert not grade(["The budget code is 2024."])


def test_digit_inside_a_time_fails():
    assert not grade(["Let's meet at 4:30 to discuss the schedule."])
    assert not grade(["Room 4 is free after 3."])


def test_wrong_or_missing_answer_fails():
    assert not grade(["The answer is 5."])
    assert not grade(["No numbers in this message."])
    assert not grade([])
