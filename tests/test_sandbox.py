"""Tests for AST-validated Python custom code sandbox."""

from __future__ import annotations

import pytest

from engine.sandbox import (
    DEFAULT_CUSTOM_TEMPLATE,
    SandboxExecutionError,
    SandboxValidationError,
    compile_custom_generator,
    validate_custom_code,
)


def test_default_template_sorts_correctly() -> None:
    validate_custom_code(DEFAULT_CUSTOM_TEMPLATE)
    data = [7, 2, 9, 1, 5]
    states = list(compile_custom_generator(DEFAULT_CUSTOM_TEMPLATE, data))
    assert states[-1]["array"] == [1, 2, 5, 7, 9]
    assert states[-1]["comparisons"] > 0
    assert states[-1]["swaps"] > 0


@pytest.mark.parametrize(
    "bad_code",
    [
        "import os\ndef custom_sort(d): yield d, 0, 1, 'Comparing'",
        "from sys import exit\ndef custom_sort(d): yield d, 0, 1, 'Comparing'",
        "def custom_sort(d):\n  eval('1+1')\n  yield d, 0, 1, 'Comparing'",
        "def custom_sort(d):\n  open('secret.txt')\n  yield d, 0, 1, 'Comparing'",
        "def custom_sort(d):\n  x = ().__class__.__bases__\n  yield d, 0, 1, 'Comparing'",
        "x = 5",  # No function defined
    ],
)
def test_sandbox_blocks_unsafe_constructs(bad_code: str) -> None:
    with pytest.raises(SandboxValidationError):
        validate_custom_code(bad_code)


def test_sandbox_enforces_max_steps_for_infinite_loop() -> None:
    infinite = """
def custom_sort(data):
    while True:
        yield data, 0, 1, "Comparing"
"""
    gen = compile_custom_generator(infinite, [3, 1, 2], max_steps=25)
    with pytest.raises(SandboxExecutionError, match="Step limit"):
        list(gen)

