"""Failure exercise step 1: record that both ALB targets are healthy.

README step: "Save a screenshot of both healthy targets."

A script can't screenshot the AWS console, so this saves the same facts to
failure/evidence/step1_healthy_targets.{txt,json}: the ECS desired and running
counts, each running task's AZ and private IP, and target-group health. The
later steps compare against this baseline. Take the console screenshot too if
your instructor requires one (EC2 > Target Groups > Targets).

Running this step starts a new exercise run and resets failure/evidence/state.json.
"""
import argparse
import sys
import time

import common as c


def is_healthy_baseline(svc, targets):
    healthy = [t for t in targets if t['state'] == 'healthy']
    return (svc['desiredCount'] == c.EXPECTED_TASKS
            and svc['runningCount'] == c.EXPECTED_TASKS
            and len(healthy) == c.EXPECTED_TASKS)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Record a healthy two-target baseline.')
    parser.add_argument('--wait', type=int, default=0, metavar='SECONDS',
                        help='keep polling up to this long for a healthy baseline (default: check once)')
    args = parser.parse_args(argv)

    out = c.stack_outputs()
    deadline = time.monotonic() + args.wait
    while True:
        svc = c.describe_service(out)
        targets = c.target_health(out)
        ok = is_healthy_baseline(svc, targets)
        if ok or time.monotonic() >= deadline:
            break
        c.log(f"Not healthy yet (running={svc['runningCount']}, healthy targets="
              f"{sum(t['state'] == 'healthy' for t in targets)}); checking again in 15s")
        time.sleep(15)
    tasks = [c.task_summary(t) for t in c.list_tasks(out)]

    text = c.render_snapshot(svc, tasks, targets)
    print(text, '\n')
    c.save_text('step1_healthy_targets', text)
    c.save_json('step1_healthy_targets', {'captured_at': c.iso(c.now()), 'healthy_baseline': ok,
                                          'service': c.service_counts(svc), 'tasks': tasks,
                                          'targets': targets})

    if not ok:
        print('\nBaseline is NOT healthy: the exercise needs desired 2 / running 2 and two healthy '
              'targets. Wait for the service to settle (or re-run with --wait 600).', file=sys.stderr)
        return 1

    c.start_run(endpoint=out['Endpoint'], cluster=out['ClusterName'], service=out['ServiceName'],
                target_group_arn=out['TargetGroupArn'], baseline_at=c.iso(c.now()),
                baseline_tasks=tasks, baseline_targets=targets,
                health_check=c.health_check_config(out))
    print('\nHealthy baseline recorded. Screenshot EC2 > Target Groups > Targets as well if required.')
    print('Next: python failure/tests/step2_stop_one_task.py')
    return 0


if __name__ == '__main__':
    sys.exit(c.run_step('Step 1 - save healthy targets', main))
