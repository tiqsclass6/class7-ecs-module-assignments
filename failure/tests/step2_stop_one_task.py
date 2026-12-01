"""Failure exercise step 2: stop ONE running service task (not the service).

README step: "Stop one running service task from the ECS console (do not
delete the service)."

This does the same thing as the console's Stop button: it calls
`aws ecs stop-task` on one task that belongs to the service. It never calls
update-service or delete-service, so the service keeps its desired count of 2
and the scheduler replaces the task, which is the behavior the exercise
demonstrates. Run it only in the instructor-approved lab sandbox.
"""
import argparse
import sys

import common as c

STOP_REASON = 'SEIR Lab02 failure exercise: student stopped one service task'


def main(argv=None):
    parser = argparse.ArgumentParser(description='Stop one running task of the Lab 02 ECS service.')
    parser.add_argument('--task-id', help='task ID (or unique prefix) to stop; default: first running task')
    parser.add_argument('--yes', action='store_true', help='skip the confirmation prompt')
    args = parser.parse_args(argv)

    state = c.require_state('baseline_at', 'step1_save_healthy_targets.py')
    if 'stopped_task_arn' in state:
        sys.exit(f"Task {state['stopped_task_id']} was already stopped in this run. "
                 'Run step 1 again to start a new run.')

    out = c.stack_outputs()
    running = [c.task_summary(t) for t in c.list_tasks(out) if t.get('lastStatus') == 'RUNNING']
    healthy_ips = {t['ip'] for t in c.target_health(out) if t['state'] == 'healthy'}
    if len(running) < c.EXPECTED_TASKS or len(healthy_ips) < c.EXPECTED_TASKS:
        sys.exit(f'Refusing to stop a task: {len(running)} running, {len(healthy_ips)} healthy targets. '
                 'The exercise needs one healthy task to survive; re-run step 1 once both are healthy.')

    if args.task_id:
        matches = [t for t in running if t['task_id'].startswith(args.task_id)]
        if len(matches) != 1:
            sys.exit(f'--task-id {args.task_id!r} matched {len(matches)} running tasks.')
        victim = matches[0]
    else:
        victim = sorted(running, key=lambda t: t['task_id'])[0]
    survivors = [t for t in running if t['task_arn'] != victim['task_arn']]

    print(c.table(['role', 'task', 'az', 'ip'],
                  [['STOP', victim['task_id'], victim['az'], victim['ip']]]
                  + [['keep', t['task_id'], t['az'], t['ip']] for t in survivors]))
    if not args.yes:
        try:
            answer = input(f"\nType STOP to stop task {victim['task_id']}: ")
        except EOFError:
            answer = ''
        if answer.strip() != 'STOP':
            print('Not stopped (pass --yes to skip this prompt).')
            return 1

    requested_at = c.now()
    response = c.aws('ecs', 'stop-task', '--cluster', out['ClusterName'],
                     '--task', victim['task_arn'], '--reason', STOP_REASON)
    after = c.task_summary(response['task'])
    c.log(f"stop-task accepted for {victim['task_id']}: desiredStatus={after['desired_status']} "
          f"lastStatus={after['last_status']}")

    c.save_json('step2_stop_task', {'stop_requested_at': c.iso(requested_at), 'reason': STOP_REASON,
                                    'stopped_task_before': victim, 'stop_task_response': after,
                                    'survivors': survivors})
    c.update_state(stopped_task_arn=victim['task_arn'], stopped_task_id=victim['task_id'],
                   stopped_task_ip=victim['ip'], stopped_task_az=victim['az'],
                   stop_requested_at=c.iso(requested_at), stop_reason=STOP_REASON,
                   survivor_task_ids=[t['task_id'] for t in survivors],
                   survivor_ips=[t['ip'] for t in survivors])
    print('\nThe service still has desired count 2; ECS will now reconcile 1 running -> 2.')
    print('Next: python failure/tests/step3_observe_stop_reason_and_events.py')
    return 0


if __name__ == '__main__':
    sys.exit(c.run_step('Step 2 - stop one task', main))
