"""Failure exercise step 5: wait until desired 2 / running 2 and both targets are healthy again.

README step: "Wait until desired 2 / running 2 and both target group entries
are healthy again."

Polls until the service shows desired=2, running=2, pending=0 and the target
group has exactly two healthy targets, then saves a final snapshot and the
total recovery time measured from the stop request.

The stopped task's old IP can stay in the target group as "draining" for the
deregistration delay (300s by default in this template). It doesn't count
against recovery. Pass --wait-for-drain to also wait until it is gone.
"""
import argparse
import sys
import time

import common as c


def main(argv=None):
    parser = argparse.ArgumentParser(description='Wait for the service to return to its desired state.')
    parser.add_argument('--timeout', type=int, default=900, help='seconds to wait (default 900)')
    parser.add_argument('--interval', type=int, default=15, help='seconds between polls (default 15)')
    parser.add_argument('--wait-for-drain', action='store_true',
                        help='also wait until no draining/unhealthy targets remain')
    args = parser.parse_args(argv)

    state = c.require_state('stop_requested_at', 'step2_stop_one_task.py')
    out = c.stack_outputs()

    deadline = time.monotonic() + args.timeout
    last_line, ok, polls = None, False, 0
    while True:
        polls += 1
        svc = c.describe_service(out)
        targets = c.target_health(out)
        healthy = [t for t in targets if t['state'] == 'healthy']
        others = [f"{t['ip']}={t['state']}" for t in targets if t['state'] != 'healthy']
        ok = (svc['desiredCount'] == c.EXPECTED_TASKS and svc['runningCount'] == c.EXPECTED_TASKS
              and svc['pendingCount'] == 0 and len(healthy) == c.EXPECTED_TASKS
              and not (args.wait_for_drain and others))
        line = (f"desired={svc['desiredCount']} running={svc['runningCount']} pending={svc['pendingCount']} "
                f"healthy targets={len(healthy)}" + (f" other targets: {', '.join(others)}" if others else ''))
        if line != last_line:
            c.log(line)
            last_line = line
        if ok or time.monotonic() >= deadline:
            break
        time.sleep(args.interval)

    observed_at = c.iso(c.now())
    # If the very first poll was already in steady state, this step can't see when
    # recovery happened. Step 4's exact healthy time is the moment recovery finished
    # (replacement RUNNING + healthy, survivor healthy), so use it when there is one.
    # Otherwise the observation time is only an upper bound.
    if polls > 1:
        recovered_at, exact, source = observed_at, True, 'observed by this step'
    elif state.get('replacement_healthy_exact') and state.get('survivor_stayed_healthy'):
        recovered_at = max((t for t in (state.get('replacement_healthy_at'), state.get('replacement_started_at')) if t),
                           key=c.parse_time)
        exact, source = True, 'replacement target turned healthy (step 4)'
    else:
        recovered_at, exact, source = observed_at, False, 'already recovered when first checked (upper bound)'
    tasks = [c.task_summary(t) for t in c.list_tasks(out)]
    text = c.render_snapshot(svc, tasks, targets)
    print('\n' + text + '\n')
    recovery = c.seconds_between(state['stop_requested_at'], recovered_at)
    c.save_text('step5_steady_state', text)
    c.save_json('step5_steady_state', {'steady_state': ok, 'observed_at': observed_at,
                                       'recovered_at': recovered_at, 'recovery_exact': exact,
                                       'recovery_source': source, 'recovery_seconds_from_stop': recovery,
                                       'service': c.service_counts(svc), 'tasks': tasks, 'targets': targets})

    if not ok:
        print(f'\nNot back to desired state after {args.timeout}s; re-run this step or check ECS events.',
              file=sys.stderr)
        return 1
    c.update_state(recovered_at=recovered_at, recovery_exact=exact, recovery_seconds=recovery,
                   final_tasks=tasks, final_targets=targets)
    if exact:
        print(f'Recovered: desired 2 / running 2 with two healthy targets, {c.fmt_duration(recovery)} after the '
              f'stop request ({source}).')
    else:
        print(f'Recovered within {c.fmt_duration(recovery)} of the stop request. That is an upper bound: the '
              'service was already recovered when this step first checked.')
    print('Next: python failure/tests/step6_query_ready_and_interest.py')
    return 0


if __name__ == '__main__':
    sys.exit(c.run_step('Step 5 - wait for steady state', main))
