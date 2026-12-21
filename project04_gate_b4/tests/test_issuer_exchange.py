import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa


@pytest.fixture
def issuer(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("ISSUER", "https://issuer.example.test")
    monkeypatch.setenv("MCP_AUDIENCE", "https://mcp-auth.seir-b3.internal/mcp")
    monkeypatch.setenv("BANK_AUDIENCE", "https://bank.seir-b3.internal/bank-read")
    monkeypatch.setenv("CLIENT_ID", "classroom-observer")
    monkeypatch.setenv("SIGNING_SECRET_ARN", "signing")
    monkeypatch.setenv("CLIENT_SECRET_ARN", "client")
    import importlib
    import issuer.handler as handler
    importlib.reload(handler)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    handler._signing_key = key
    handler._client_secret = "student-secret-value"
    handler._gateway_secret = "gateway-secret-value"
    handler._reviewer_secret = "reviewer-secret-value"
    handler._load = lambda: None
    return handler, key


def _event(form: str) -> dict:
    return {"requestContext": {"http": {"method": "POST"}}, "rawPath": "/token", "body": form, "headers": {}}


def test_gateway_exchanges_mcp_token_for_bank_workload(issuer):
    handler, key = issuer
    student = handler.handler(_event(
        "grant_type=client_credentials&client_id=classroom-observer&client_secret=student-secret-value&lab_case=valid"
    ), None)
    assert student["statusCode"] == 200
    import json
    access = json.loads(student["body"])["access_token"]
    exchanged = handler.handler(_event(
        "grant_type=urn:ietf:params:oauth:grant-type:token-exchange"
        "&client_id=classroom-gateway&client_secret=gateway-secret-value"
        "&subject_token=" + access +
        "&subject_token_type=urn:ietf:params:oauth:token-type:access_token"
        "&audience=https://bank.seir-b3.internal/bank-read"
    ), None)
    assert exchanged["statusCode"] == 200
    bank = json.loads(exchanged["body"])["access_token"]
    assert bank != access
    claims = jwt.decode(bank, key.public_key(), algorithms=["RS256"], audience=handler.BANK_AUDIENCE, issuer=handler.ISSUER)
    assert claims["token_use"] == "bank_workload"
    assert claims["client_id"] == "classroom-gateway"
    assert claims["account_ids"] == [1001]
    mcp_claims = jwt.decode(access, key.public_key(), algorithms=["RS256"], audience=handler.AUDIENCE, issuer=handler.ISSUER)
    assert mcp_claims["aud"] == handler.AUDIENCE


def test_student_client_cannot_exchange_and_reviewer_is_separate(issuer):
    handler, key = issuer
    denied = handler.handler(_event(
        "grant_type=urn:ietf:params:oauth:grant-type:token-exchange"
        "&client_id=classroom-observer&client_secret=student-secret-value"
        "&subject_token=a.b.c&subject_token_type=urn:ietf:params:oauth:token-type:access_token"
        "&audience=https://bank.seir-b3.internal/bank-read"
    ), None)
    assert denied["statusCode"] == 401
    reviewed = handler.handler(_event(
        "grant_type=client_credentials&client_id=classroom-reviewer&client_secret=reviewer-secret-value"
    ), None)
    assert reviewed["statusCode"] == 200
    import json
    token = json.loads(reviewed["body"])["access_token"]
    claims = jwt.decode(token, key.public_key(), algorithms=["RS256"], audience=handler.REVIEW_AUDIENCE, issuer=handler.ISSUER)
    assert claims["sub"] == "classroom-reviewer"
    assert claims["roles"] == ["incident_reviewer"]
    assert "banking:read" not in claims.get("scope", "")
    assert int(claims["exp"]) > int(time.time())
