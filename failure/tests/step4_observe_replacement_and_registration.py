"""Failure exercise step 4: observe replacement task creation and target registration.

README step: "Observe replacement task creation and target registration."

Polls ECS and the target group and prints every change it sees:
  * the replacement task the service scheduler starts (PROVISIONING -> PENDING
    -> ACTIVATING -> RUNNING), with its new private IP and AZ;
  * the replacement IP being registered in the target group and turning
    healthy once it passes the /ready health check (this can take only
    seconds, so `initial` may never be seen);
  * the stopped task's lifecycle and its IP draining, then being deregistered;
  * whether the surviving task stayed healthy the whole time.
It finishes once the replacement task is RUNNING and its target is healthy.

Run it straight after step 3's quick pass. The replacement usually turns healthy
within a couple of minutes of the stop. If the target is already healthy when
this step first sees it, the ECS "registered" event is used as a lower bound:
a first sighting within HEALTHY_WINDOW_MAX seconds of it still pins the time.
Otherwise the time is reported as an upper bound ("healthy by ...").
"""
import argparse
import sys
import time

import common as c


def main(argv=None):
    parser = argparse.ArgumentParser(description='Watch the service replace the stopped task.')
    parser.add_argument('--timeout', type=int, default=900, help='seconds to keep watching (default 900)')
    parser.add_argument('--interval', type=int, default=10, help='seconds between polls (default 10)')
    args = parser.parse_args(argv)

    state = c.require_state('stop_requested_at', 'step2_stop_one_task.py')
    out = c.stack_outputs()
    baseline_ids = {t['task_id'] for t in state['baseline_tasks']}
    stopped_ip = state.get('stopped_task_ip')
    survivor_ips = set(state.get('survivor_ips', []))

    timeline, seen, first_target_state = [], {}, {}
    replacement, replacement_healthy_at, stopped_task = None, None, None
    survivor_stayed_healthy = True

    def record(key, value, message):
        if seen.get(key) != value:
            seen[key] = value
            timeline.append({'observed_at': c.iso(c.now()), 'event': message})
            c.log(message)

    def role(ip):
        if ip == stopped_ip:
            return 'stopped task'
        if replacement and ip == replacement['ip']:
            return 'replacement'
        return 'survivor' if ip in survivor_ips else 'other'

    deadline = time.monotonic() + args.timeout
    while True:
        new_tasks = [c.task_summary(t) for t in c.list_tasks(out) if t['taskArn'].rsplit('/', 1)[-1] not in baseline_ids]
        if new_tasks:
            replacement = max(new_tasks, key=lambda t: t['created_at'] or '')
            for t in new_tasks:
                record(('task', t['task_id']), t['last_status'],
                       f"replacement task {t['task_id']} {t['last_status']} (az={t['az']}, ip={t['ip']})")

        found = c.describe_tasks(out, [state['stopped_task_arn']])
        if found:
            stopped_task = c.task_summary(found[0])
            record(('stopped', stopped_task['task_id']), stopped_task['last_status'],
                   f"stopped task {stopped_task['task_id']} {stopped_task['last_status']}")

        targets = c.target_health(out)
        current_ips = set()
        for t in targets:
            current_ips.add(t['ip'])
            first_target_state.setdefault(t['ip'], t['state'])
            detail = f" ({t['reason']})" if t['reason'] else ''
            record(('target', t['ip']), t['state'], f"target {t['ip']} [{role(t['ip'])}] -> {t['state']}{detail}")
            if t['ip'] in survivor_ips and t['state'] != 'healthy':
                survivor_stayed_healthy = False
            if replacement and t['ip'] == replacement['ip'] and t['state'] == 'healthy' and not replacement_healthy_at:
                replacement_healthy_at = c.iso(c.now())
        for key in [k for k in seen if k[0] == 'target' and k[1] not in current_ips and seen[k] != 'removed']:
            record(key, 'removed', f"target {key[1]} [{role(key[1])}] deregistered (no longer in target group)")
        for ip in survivor_ips - current_ips:
            survivor_stayed_healthy = False
            record(('target', ip), 'removed', f'target {ip} [survivor] is missing from the target group')

        done = replacement and replacement['last_status'] == 'RUNNING' and replacement_healthy_at
        if done or time.monotonic() >= deadline:
            break
        time.sleep(args.interval)

    svc = c.describe_service(out)
    events = c.service_events(svc, c.parse_time(state['stop_requested_at']) - c.CLOCK_SKEW)
    registered_at = c.registered_event_time(events)
    print(f'\nECS service events since the stop ({len(events)}):')
    for event in events:
        print(f"  {event['at']}  {event['message']}")

    # Exact if we saw the replacement target in a non-healthy state first, or if we
    # first saw it healthy soon after ECS registered it (it can't be healthy before).
    healthy_window = None
    healthy_exact = bool(replacement_healthy_at and replacement
                         and first_target_state.get(replacement['ip']) not in (None, 'healthy'))
    if replacement_healthy_at and not healthy_exact:
        healthy_window = c.registration_window(registered_at, replacement_healthy_at)
        healthy_exact = healthy_window is not None

    c.save_json('step4_replacement_and_registration', {
        'replacement_task': replacement, 'replacement_target_healthy_observed_at': replacement_healthy_at,
        'replacement_healthy_exact': healthy_exact, 'replacement_healthy_window': healthy_window,
        'replacement_registered_at': registered_at,
        'survivor_stayed_healthy': survivor_stayed_healthy, 'stopped_task': stopped_task, 'timeline': timeline,
        'final_targets': targets, 'service': c.service_counts(svc), 'service_events': events})

    if stopped_task and stopped_task['last_status'] == 'STOPPED':
        c.update_state(stopped_at=stopped_task['stopped_at'], stopped_task_last_status='STOPPED',
                       stopped_exit_codes=[ct['exit_code'] for ct in stopped_task['containers']])
    if not replacement:
        print(f'\nNo replacement task appeared within {args.timeout}s. Check ECS service events '
              'and the README troubleshooting table.', file=sys.stderr)
        return 1
    c.update_state(replacement_task_id=replacement['task_id'], replacement_ip=replacement['ip'],
                   replacement_az=replacement['az'], replacement_created_at=replacement['created_at'],
                   replacement_started_at=replacement['started_at'], replacement_registered_at=registered_at,
                   replacement_healthy_at=replacement_healthy_at, replacement_healthy_exact=healthy_exact,
                   replacement_healthy_window=healthy_window, survivor_stayed_healthy=survivor_stayed_healthy)
    if not done:
        print(f"\nReplacement {replacement['task_id']} is {replacement['last_status']} but its target is not "
              f'healthy yet after {args.timeout}s; re-run this step to keep watching.', file=sys.stderr)
        return 1

    stop_at = state['stop_requested_at']
    print(f"\nReplacement {replacement['task_id']} created "
          f"{c.fmt_duration(c.seconds_between(stop_at, replacement['created_at']))} after the stop, RUNNING after "
          f"{c.fmt_duration(c.seconds_between(stop_at, replacement['started_at']))}, target registered after "
          f"{c.fmt_duration(c.seconds_between(stop_at, registered_at))} (AWS timestamps).")
    healthy_after = c.fmt_duration(c.seconds_between(stop_at, replacement_healthy_at))
    if healthy_window is not None and healthy_window < 1:
        print(f'Target was healthy as soon as ECS registered it, {healthy_after} after the stop.')
    elif healthy_window is not None:
        print(f'Target turned healthy between {c.fmt_duration(c.seconds_between(stop_at, registered_at))} (ECS '
              f'registered it) and {healthy_after} (first seen healthy) after the stop, a window of '
              f'{c.fmt_duration(healthy_window)}.')
    elif healthy_exact:
        print(f'Target turned healthy ~{healthy_after} after the stop (to within the {args.interval}s polling interval).')
    else:
        print(f'Target was already healthy when this step first looked, {healthy_after} after the stop, so that is '
              'only an upper bound. Run step 4 right after step 3 to time it exactly.')
    print(f'Survivor stayed healthy: {survivor_stayed_healthy}.')
    print('Next: python failure/tests/step5_wait_for_steady_state.py')
    return 0


if __name__ == '__main__':
    sys.exit(c.run_step('Step 4 - replacement and target registration', main))
