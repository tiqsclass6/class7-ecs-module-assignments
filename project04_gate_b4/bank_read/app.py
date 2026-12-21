"""A dedicated PRIVATE read-only Banking FastAPI service.

Do not mount this router onto the existing PUBLIC classroom banking ALB.
Run with a database principal that has SELECT on accounts/transfers ONLY.
The adapter accepts only a bank-audience gateway workload token and checks
the requested account against the token account_ids claim.
"""
from __future__ import annotations
import os
import time
from fastapi import Request
from contracts.audit import AuditEvent, emit, new_id, parse_id
from fastapi import FastAPI, Header, HTTPException, Query
from psycopg.rows import dict_row
import psycopg
from contracts.models import AccountOutput, HistoryOutput, TransferItem
from bank_read.cursor import encode_cursor, decode_cursor
from bank_read.workload import BankAuthFailed, authorize_account, bearer_token, verify_bank_token

app = FastAPI(title="SEIR Private Banking Read Adapter", docs_url=None, redoc_url=None, openapi_url=None)

def _workload_ok(authorization: str | None) -> bool:
    token = bearer_token(authorization)
    if token is None:
        return False
    try:
        verify_bank_token(token)
        return True
    except BankAuthFailed:
        return False

@app.middleware("http")
async def audit_requests(request: Request, call_next):
    start = time.monotonic()
    provided = request.headers.get("X-Correlation-ID")
    # Accept a propagated correlation ID only with a verified bank workload token.
    authorized = _workload_ok(request.headers.get("authorization"))
    cid = (parse_id(provided) if authorized else None) or new_id()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Correlation-ID"] = str(cid)
        return response
    finally:
        reason = "OK" if 200 <= status < 300 else ("UNAUTHORIZED" if status in (401,403) else "NOT_FOUND" if status == 404 else "INVALID_INPUT" if status == 422 else "DEPENDENCY_UNAVAILABLE")
        emit(AuditEvent(correlation_id=cid, component="bank_read", operation="http_read",
                        outcome="allow" if reason == "OK" else "deny" if reason in ("UNAUTHORIZED", "NOT_FOUND", "INVALID_INPUT") else "error",
                        reason_code=reason, status_code=status, duration_ms=max(0,round((time.monotonic()-start)*1000))))

def require_account(authorization: str | None, account_id: int) -> None:
    try:
        authorize_account(authorization, account_id)
    except BankAuthFailed as exc:
        status = 403
        raise HTTPException(status_code=status, detail="forbidden") from exc

def get_db():
    dsn = os.environ.get("BANK_READ_DSN", "")
    if dsn:
        return psycopg.connect(dsn, row_factory=dict_row, connect_timeout=3)
    host = os.getenv("DB_HOST")
    password = os.getenv("DB_READ_PASSWORD")
    if not host or not password:
        raise HTTPException(503, "read database unavailable")
    return psycopg.connect(host=host, dbname=os.getenv("DB_NAME", "seir_lab03"),
                           user="seir_bank_reader", password=password, port=5432,
                           sslmode="require", row_factory=dict_row, connect_timeout=3)

def money(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"

@app.get("/internal/health")
def health():
    return {"status": "alive"}  # Do not route business data on this probe.

@app.get("/internal/v1/accounts/{account_id}", response_model=AccountOutput)
def account(account_id: int, authorization: str | None = Header(default=None)):
    if account_id <= 0:
        raise HTTPException(422, "invalid account_id")
    require_account(authorization, account_id)
    try:
        with get_db() as db:
            row = db.execute("SELECT account_id, display_name, currency, balance_cents FROM accounts WHERE account_id=%s", (account_id,)).fetchone()
    except psycopg.Error:
        raise HTTPException(503, "read database unavailable") from None
    if row is None:
        raise HTTPException(404, "account not found")
    return AccountOutput(account_id=row["account_id"],display_name=row["display_name"],currency=row["currency"].strip(),balance=money(row["balance_cents"]))

@app.get("/internal/v1/accounts/{account_id}/transactions", response_model=HistoryOutput)
def history(account_id: int, limit: int = Query(20,ge=1,le=50), cursor: str | None = Query(default=None,max_length=512), authorization: str | None = Header(default=None)):
    if account_id <= 0:
        raise HTTPException(422, "invalid account_id")
    require_account(authorization, account_id)
    position = decode_cursor(cursor, account_id) if cursor else None
    try:
        with get_db() as db:
            present=db.execute("SELECT 1 FROM accounts WHERE account_id=%s",(account_id,)).fetchone()
            if not present:
                raise HTTPException(404,"account not found")
            if position:
                rows=db.execute("""SELECT transfer_id, from_account, to_account, amount_cents, created_at
                    FROM transfers WHERE (from_account=%s OR to_account=%s)
                    AND (created_at, transfer_id) < (%s,%s)
                    ORDER BY created_at DESC, transfer_id DESC LIMIT %s""",
                    (account_id,account_id,position[0],position[1],limit+1)).fetchall()
            else:
                rows=db.execute("""SELECT transfer_id, from_account, to_account, amount_cents, created_at
                    FROM transfers WHERE from_account=%s OR to_account=%s
                    ORDER BY created_at DESC, transfer_id DESC LIMIT %s""",
                    (account_id,account_id,limit+1)).fetchall()
    except psycopg.Error:
        raise HTTPException(503, "read database unavailable") from None
    has_more=len(rows)>limit
    page=rows[:limit]
    entries=[TransferItem(transfer_id=str(r['transfer_id']),created_at=r['created_at'],
        direction='OUT' if r['from_account']==account_id else 'IN',
        amount=money(r['amount_cents']),
        counterparty_account=r['to_account'] if r['from_account']==account_id else r['from_account']) for r in page]
    next_cursor=encode_cursor(account_id,page[-1]['created_at'],page[-1]['transfer_id']) if has_more else None
    return HistoryOutput(account_id=account_id,items=entries,next_cursor=next_cursor)
