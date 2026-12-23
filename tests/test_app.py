"""These tests use a fake Claude client, so they are free and need no API key."""

import csv
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import main
from app.triage import Triage, TriageError, triage_message


def make_triage(**changes) -> Triage:
    values = dict(
        category="order", language="es", urgent=False, needs_human=False,
        summary="Wants wine", draft_reply="¡Hola! El equipo te confirma.",
    )
    return Triage(**{**values, **changes})


def fake_client(parsed):
    calls = []

    def parse(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(parsed_output=parsed, stop_reason="end_turn")

    return SimpleNamespace(messages=SimpleNamespace(parse=parse), calls=calls)


@pytest.fixture
def web(monkeypatch, tmp_path):
    monkeypatch.setenv("WEBHOOK_SECRET", "s3cret")
    monkeypatch.setenv("LOG_FILE", str(tmp_path / "log.csv"))
    monkeypatch.setattr(main, "triage_message", lambda message: make_triage())
    return TestClient(main.app)


HEADERS = {"X-Webhook-Secret": "s3cret"}


def test_complaints_always_go_to_a_human():
    client = fake_client(make_triage(category="complaint", needs_human=False))
    assert triage_message("Llegó rota", client).needs_human is True


def test_customer_text_is_sent_as_marked_data():
    client = fake_client(make_triage())
    triage_message("Hola", client)
    assert client.calls[0]["messages"][0]["content"] == "<customer_message>\nHola\n</customer_message>"


def test_empty_model_answer_is_an_error():
    with pytest.raises(TriageError):
        triage_message("Hola", fake_client(None))


def test_webhook_saves_and_returns_the_draft(web, tmp_path):
    res = web.post("/inquiries", json={"message": "=SUM(A1)"}, headers=HEADERS)
    assert res.status_code == 200
    assert res.json()["category"] == "order"
    with open(tmp_path / "log.csv", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 1
    assert rows[0]["message"] == "'=SUM(A1)"


@pytest.mark.parametrize("headers", [{}, {"X-Webhook-Secret": "wrong"}])
def test_webhook_rejects_bad_secret(web, headers):
    assert web.post("/inquiries", json={"message": "Hola"}, headers=headers).status_code == 401


def test_webhook_rejects_empty_message(web):
    assert web.post("/inquiries", json={"message": ""}, headers=HEADERS).status_code == 422


def test_ai_failure_returns_502_and_saves_nothing(web, monkeypatch, tmp_path):
    def fail(message):
        raise TriageError("no answer")

    monkeypatch.setattr(main, "triage_message", fail)
    assert web.post("/inquiries", json={"message": "Hola"}, headers=HEADERS).status_code == 502
    assert not (tmp_path / "log.csv").exists()
