import pytest
pytest.importorskip("psycopg", reason="PostgreSQL integration dependency unavailable in offline test runtime")
import pytest
from fastapi.testclient import TestClient
from bank_read.app import app
from bank_read.cursor import encode_cursor,decode_cursor
from bank_read.workload import BankAuthFailed
from datetime import datetime,timezone
from uuid import uuid4

client=TestClient(app)
BANK_TOKEN="header.payload.signature"

def _allow(monkeypatch, accounts=(1001,)):
    def verify(token):
        if token != BANK_TOKEN:
            raise BankAuthFailed("invalid_token")
        return {"account_ids": list(accounts), "token_use": "bank_workload"}
    def authorize(authorization, account_id):
        if authorization != "Bearer " + BANK_TOKEN:
            raise BankAuthFailed("missing_token")
        if account_id not in accounts:
            raise BankAuthFailed("account_denied")
        return {"account_ids": list(accounts)}
    monkeypatch.setattr("bank_read.app.verify_bank_token", verify)
    monkeypatch.setattr("bank_read.app.authorize_account", authorize)

def test_adapter_requires_token(monkeypatch):
    _allow(monkeypatch)
    assert client.get('/internal/v1/accounts/1001').status_code==403
    assert client.get('/internal/v1/accounts/1001',headers={'Authorization':'Bearer wrong.token.value'}).status_code==403
    assert client.get('/internal/v1/accounts/1001',headers={'X-Internal-Service-Token':'s'*40}).status_code==403

def test_adapter_rejects_account_outside_token(monkeypatch):
    _allow(monkeypatch, accounts=(1001,))
    response=client.get('/internal/v1/accounts/9999',headers={'Authorization':'Bearer '+BANK_TOKEN})
    assert response.status_code==403

def test_cursor_tamper_and_cross_account(monkeypatch):
    monkeypatch.setenv('CURSOR_SIGNING_KEY','c'*40)
    token=encode_cursor(1001,datetime.now(timezone.utc),uuid4())
    assert decode_cursor(token,1001)
    from fastapi import HTTPException
    with pytest.raises(HTTPException):decode_cursor(token,1002)
    altered=('A' if token[-1]!='A' else 'B') + token[1:]
    with pytest.raises(HTTPException):decode_cursor(altered,1001)

def test_invalid_pagination_rejected_before_db(monkeypatch):
    _allow(monkeypatch)
    res=client.get('/internal/v1/accounts/1001/transactions?limit=51',headers={'Authorization':'Bearer '+BANK_TOKEN})
    assert res.status_code==422
