"""Show the critical rules WITHOUT touching the database.

Feeds a mocked unbalanced transfer and a mocked transfer with a missing ledger
entry to the same analyze()/supervisor() code the LangGraph nodes use. The README
forbids corrupting the real ledger to test critical alerts; this is the safe way.

Run inside the app image:  docker compose run --rm --no-deps -T api python - < scripts/gate04_mock_critical.py
"""
import json
from monitor.core import report

evidence = {
    'window_hours': 24, 'scanned_transfers': 2, 'large_transfers': [], 'high_velocity': [],
    'unbalanced': [{'transfer_id': '00000000-0000-4000-8000-00000000000a', 'net_delta_cents': 100, 'entries': 2}],
    'missing_entries': [{'transfer_id': '00000000-0000-4000-8000-00000000000b', 'entries': 1}],
}
print(json.dumps(report(evidence, 'mock-run', 'mock-time'), sort_keys=True))
