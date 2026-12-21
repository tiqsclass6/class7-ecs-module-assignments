"""Print a ledger integrity digest. Never print balances, names, or credentials."""
from __future__ import annotations

import hashlib
import json
import os

import psycopg


def main() -> None:
    password = os.environ["DB_READ_PASSWORD"]
    host = os.environ["DB_HOST"]
    digest = hashlib.sha256()
    accounts = 0
    transfers = 0
    with psycopg.connect(
        host=host, dbname=os.environ.get("DB_NAME", "seir_lab03"), user="seir_bank_reader",
        password=password, port=5432, sslmode="require", connect_timeout=5,
    ) as conn:
        for row in conn.execute(
            "SELECT account_id, display_name, currency, balance_cents FROM accounts ORDER BY account_id"
        ):
            accounts += 1
            digest.update(repr(tuple(row)).encode("utf-8"))
            digest.update(b"\n")
        for row in conn.execute(
            "SELECT transfer_id, from_account, to_account, amount_cents, created_at FROM transfers ORDER BY transfer_id"
        ):
            transfers += 1
            digest.update(repr(tuple(row)).encode("utf-8"))
            digest.update(b"\n")
        try:
            grants = conn.execute(
                """
                SELECT privilege_type
                FROM information_schema.role_table_grants
                WHERE grantee = 'seir_bank_reader' AND table_name IN ('accounts', 'transfers')
                ORDER BY table_name, privilege_type
                """
            ).fetchall()
            privileges = sorted({row[0] for row in grants})
        except psycopg.Error:
            privileges = ["UNAVAILABLE"]
    print(json.dumps({
        "accounts": accounts,
        "transfers": transfers,
        "ledger_sha256": digest.hexdigest(),
        "reader_privileges": privileges,
    }, separators=(",", ":")))


if __name__ == "__main__":
    main()
