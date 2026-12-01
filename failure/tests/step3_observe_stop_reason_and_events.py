"""Failure exercise step 3: observe the stopped task's reason and the service event history.

README step: "Observe the stopped task reason and ECS service event history."

A stopped service task doesn't reach STOPPED right away. It goes through:
  DEACTIVATING  while ECS deregisters its target (~35s after the stop) and
                the ALB drains it (the target group's deregistration delay,
                300s by default), then
  STOPPING      while the container shuts down (includes the 30s stop
                timeout; about a minute in the 2026-11-15 run), then
  DEPROVISIONING briefly, while the network interface is removed, then
  STOPPED       with a container exit code (7m 00s after the stop in that run).

So this step runs in two passes:
  * Default (quick) pass, right after step 2: waits only until ECS shows the
    stop code and reason, prints the service events, and returns, so step 4
    can watch the replacement task start in real time.
  * --wait-for-stopped pass, later (after step 6): waits for STOPPED and
    records the final exit code for the incident report. The full runner
    does this pass for you.

What to expect at STOPPED: the adapter runs as PID 1 without a SIGTERM handler,
and Linux ignores SIGTERM for PID 1 by default, so ECS waits out the 30s stop
timeout and sends SIGKILL. The container usually exits with code 137.
"""
import argparse
import sys
import time

import common as c


def explain_status(status, drain):
    if status == 'DEACTIVATING':
        return f'ALB is draining the old target (deregistration delay {drain}s)'
    if status == 'STOPPING':
        return f'waiting for the container to exit (SIGKILL after {c.STOP_TIMEOUT_SECONDS}s)'
    return 'waiting for ECS'


def main(argv=None):
    parser = argparse.ArgumentParser(description='Show why the stopped task stopped, and service events.')
    parser.add_argument('--wait-for-stopped', action='store_true',
                        help='keep polling until the task is STOPPED to capture its exit code (takes minutes)')
    parser.add_argument('--timeout', type=int,
                        help='seconds to wait (default: 60, or drain delay + 270 with --wait-for-stopped)')
    args = parser.parse_args(argv)

    state = c.require_state('stopped_task_arn', 'step2_stop_one_task.py')
    drain = c.deregistration_delay(state)
    timeout = args.timeout or (drain + c.STOP_TIMEOUT_SECONDS + 240 if args.wait_for_stopped else 60)
    out = c.stack_outputs()
    task_id = state['stopped_task_id']
    if args.wait_for_stopped:
        c.log(f'Waiting up to {c.fmt_duration(timeout)} for task {task_id} to reach STOPPED')

    start = time.monotonic()
    next_progress = 60
    transitions, last_status, task = [], None, None
    while True:
        data = c.aws('ecs', 'describe-tasks', '--cluster', out['ClusterName'], '--tasks', state['stopped_task_arn'])
        if not data.get('tasks'):
            sys.exit(f"ECS no longer returns task {task_id} ({data.get('failures')}). Stopped tasks are only "
                     'kept for a limited time (about an hour); start a new run from step 1.')
        task = c.task_summary(data['tasks'][0])
        if task['last_status'] != last_status:
            last_status = task['last_status']
            transitions.append({'observed_at': c.iso(c.now()), 'last_status': last_status})
            c.log(f'task {task_id}: lastStatus={last_status}')
        if last_status == 'STOPPED':
            break
        if not args.wait_for_stopped and task['stop_code'] and last_status != 'RUNNING':
            break
        elapsed = time.monotonic() - start
        if elapsed >= timeout:
            break
        if args.wait_for_stopped and elapsed >= next_progress:
            c.log(f'still {last_status} after {c.fmt_duration(elapsed)}: {explain_status(last_status, drain)}')
            next_progress += 60
        time.sleep(5)

    print('\nStopped task details:')
    print(c.table(['field', 'value'], [
        ['task', task_id], ['az / ip', f"{task['az']} / {task['ip']}"],
        ['last status', task['last_status']],
        ['stop code', task['stop_code']], ['stopped reason', task['stopped_reason']],
        ['stopping at', task['stopping_at']], ['stopped at', task['stopped_at'] or '(not stopped yet)'],
        ['time to stop', c.fmt_duration(c.seconds_between(state['stop_requested_at'], task['stopped_at']))],
    ] + [[f"container {ct['name']}", f"exit={ct['exit_code']} status={ct['last_status']} {ct['reason'] or ''}"]
         for ct in task['containers']]))

    if last_status != 'STOPPED':
        print(f'\nThe task is {last_status}: {explain_status(last_status, drain)}. ECS keeps a stopped service '
              f'task in DEACTIVATING while the ALB drains it ({drain}s here), then STOPPING (at least '
              f'{c.STOP_TIMEOUT_SECONDS}s) and briefly DEPROVISIONING, and only then reports STOPPED with an '
              'exit code.')

    svc = c.describe_service(out)
    since = c.parse_time(state['stop_requested_at']) - c.CLOCK_SKEW
    events = c.service_events(svc, since)
    print(f"\nECS service events since the stop ({len(events)}):")
    for event in events:
        print(f"  {event['at']}  {event['message']}")
    if not events:
        print('  (none yet; the scheduler usually logs "has started 1 tasks" within a minute)')

    name = 'step3_stopped_task_final' if args.wait_for_stopped else 'step3_stop_reason_and_events'
    c.save_json(name, {'task': task, 'status_transitions': transitions,
                       'service': c.service_counts(svc), 'service_events': events})
    values = {'stop_code': task['stop_code'], 'stopped_reason': task['stopped_reason'],
              'stopped_task_last_status': last_status}
    if last_status == 'STOPPED':
        values.update(stopped_at=task['stopped_at'],
                      stopped_exit_codes=[ct['exit_code'] for ct in task['containers']])
    c.update_state(**values)

    if args.wait_for_stopped:
        if last_status != 'STOPPED':
            print(f'\nStill {last_status} after {c.fmt_duration(timeout)}; re-run with --wait-for-stopped.',
                  file=sys.stderr)
            return 1
        print('\nNext: python failure/tests/step7_write_incident_report.py')
        return 0
    if not task['stop_code']:
        print(f'\nECS has not recorded a stop code after {timeout}s; re-run this step.', file=sys.stderr)
        return 1
    print('\nStop reason recorded. Run step 4 now to watch the replacement start in real time.')
    if last_status != 'STOPPED':
        print('After step 6, capture the exit code with:\n'
              '  python failure/tests/step3_observe_stop_reason_and_events.py --wait-for-stopped')
    print('Next: python failure/tests/step4_observe_replacement_and_registration.py')
    return 0


if __name__ == '__main__':
    sys.exit(c.run_step('Step 3 - stop reason and service events', main))
