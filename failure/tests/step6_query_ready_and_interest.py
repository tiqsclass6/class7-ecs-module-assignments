"""Failure exercise step 6: query /ready and /v1/interest again after recovery.

README step: "Query /ready and /v1/interest again."

Calls the ALB endpoint and checks:
  * GET  /ready        -> 200 {"status": "ready"} (this runs a real COBOL calculation)
  * POST /v1/interest  -> interest 100.00, total 1100.00 for 1000.00 at 5% for 2 years
It also calls GET /v1/info several times to show which task hostnames answer.
A short sample doesn't guarantee both tasks show up.
"""
import argparse
import sys
from collections import Counter

import common as c


def main(argv=None):
    parser = argparse.ArgumentParser(description='Re-check /ready and /v1/interest through the ALB.')
    parser.add_argument('--info-calls', type=int, default=12, help='number of /v1/info calls (default 12)')
    args = parser.parse_args(argv)

    endpoint = c.stack_outputs()['Endpoint'].rstrip('/')
    print(f'Endpoint: {endpoint}\n')

    ready_status, ready_body = c.http('GET', f'{endpoint}/ready')
    ready_ok = ready_status == 200 and ready_body.get('status') == 'ready'
    print(f"GET  /ready        -> {ready_status} {ready_body}  [{'PASS' if ready_ok else 'FAIL'}]")

    interest_status, interest_body = c.http('POST', f'{endpoint}/v1/interest', c.INTEREST_REQUEST)
    interest_ok = interest_status == 200 and all(interest_body.get(k) == v for k, v in c.INTEREST_EXPECTED.items())
    print(f"POST /v1/interest  -> {interest_status} {interest_body}  [{'PASS' if interest_ok else 'FAIL'}]")
    print(f'     request {c.INTEREST_REQUEST}, expected {c.INTEREST_EXPECTED}')

    hosts = Counter()
    for _ in range(args.info_calls):
        status, body = c.http('GET', f'{endpoint}/v1/info')
        hosts[body.get('task', f'error:{status}')] += 1
    print(f'\nGET  /v1/info x{args.info_calls} -> answered by: ' + ', '.join(f'{h} ({n})' for h, n in hosts.items()))

    if ready_status is None or interest_status is None:
        print('\nNo HTTP response. Check that your current public IP still matches ALLOWED_CIDR '
              '(the ALB security group only allows that /32).', file=sys.stderr)

    checked_at = c.iso(c.now())
    c.save_json('step6_ready_and_interest', {
        'checked_at': checked_at, 'endpoint': endpoint,
        'ready': {'status': ready_status, 'body': ready_body, 'pass': ready_ok},
        'interest': {'request': c.INTEREST_REQUEST, 'expected': c.INTEREST_EXPECTED,
                     'status': interest_status, 'body': interest_body, 'pass': interest_ok},
        'info_hosts': dict(hosts)})
    if c.STATE_FILE.exists():
        c.update_state(post_checks_at=checked_at, ready_ok=ready_ok, ready_response=ready_body,
                       interest_ok=interest_ok, interest_response=interest_body, info_hosts=dict(hosts))

    if not (ready_ok and interest_ok):
        return 1
    print('\nNext: python failure/tests/step7_write_incident_report.py')
    return 0


if __name__ == '__main__':
    sys.exit(c.run_step('Step 6 - query /ready and /v1/interest', main))
