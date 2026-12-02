"""Interactive prompt helpers and the error-handling boundary."""

from __future__ import annotations

import pytest

from momentum.cli import ProductivityCLI
from momentum.exceptions import ValidationError


@pytest.fixture()
def cli(service):
    return ProductivityCLI(service)


def _feed(monkeypatch, answers):
    iterator = iter(answers)
    monkeypatch.setattr("builtins.input", lambda *_: next(iterator))


def test_text_prompt_retries_after_invalid_input(cli, monkeypatch, capsys):
    _feed(monkeypatch, ["   ", "Valid title"])
    assert cli._text("Title") == "Valid title"
    assert "cannot be empty" in capsys.readouterr().out


def test_choice_prompt_accepts_a_number(cli, monkeypatch):
    _feed(monkeypatch, ["2"])
    assert cli._choice("Category", ["Study", "Work", "Health"]) == "Work"


def test_choice_prompt_accepts_a_name(cli, monkeypatch):
    _feed(monkeypatch, ["health"])
    assert cli._choice("Category", ["Study", "Work", "Health"]) == "Health"


def test_choice_prompt_allows_any_when_requested(cli, monkeypatch):
    _feed(monkeypatch, [""])
    assert cli._choice("Category", ["Study", "Work"], allow_any=True) is None


def test_date_prompt_rejects_impossible_date(cli, monkeypatch, capsys):
    _feed(monkeypatch, ["2026-02-30", "2026-03-01"])
    assert cli._date("Due date") == "2026-03-01"
    assert "real date" in capsys.readouterr().out


def test_hours_prompt_enforces_range(cli, monkeypatch, capsys):
    _feed(monkeypatch, ["25", "2.5"])
    assert cli._hours("Estimated hours") == 2.5
    assert "between 0 and 24" in capsys.readouterr().out


def test_dispatch_handles_validation_errors(cli, capsys):
    def boom():
        raise ValidationError("friendly message")

    cli._dispatch(boom)
    output = capsys.readouterr().out
    assert "[!] friendly message" in output


def test_dispatch_handles_unexpected_errors(cli, capsys):
    def boom():
        raise RuntimeError("unexpected")

    cli._dispatch(boom)
    output = capsys.readouterr().out
    assert "Unexpected error (RuntimeError)" in output


def test_confirm_accepts_yes(cli, monkeypatch):
    _feed(monkeypatch, ["yes"])
    assert cli._confirm("Continue?") is True
