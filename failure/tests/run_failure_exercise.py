"""Run failure-exercise steps 1-7 in order, stopping at the first step that fails.

Order: 1, 2, 3 (quick: stop reason), 4, 5, 6, 3b (wait for the stopped task to
finish draining and record its exit code), 7. Step 3's quick pass returns at
once, so step 4 watches the replacement start in real time.

    python failure/tests/run_failure_exercise.py         # asks before stopping a task
    python failure/tests/run_failure_exercise.py --yes   # no confirmation prompt

Each step can also be run on its own, e.g. to re-watch step 4.
"""
import argparse
import sys

import common as c
import step1_save_healthy_targets as step1
import step2_stop_one_task as step2
import step3_observe_stop_reason_and_events as step3
import step4_observe_replacement_and_registration as step4
import step5_wait_for_steady_state as step5
import step6_query_ready_and_interest as step6
import step7_write_incident_report as step7


def main(argv=None):
    parser = argparse.ArgumentParser(description='Run the whole Lab 02 failure exercise.')
    parser.add_argument('--yes', action='store_true', help='stop the task without a confirmation prompt')
    args = parser.parse_args(argv)

    steps = [
        ('Step 1: save healthy targets', step1.main, ['--wait', '600']),
        ('Step 2: stop one task', step2.main, ['--yes'] if args.yes else []),
        ('Step 3: stop reason and service events', step3.main, []),
        ('Step 4: replacement and target registration', step4.main, []),
        ('Step 5: wait for steady state', step5.main, []),
        ('Step 6: query /ready and /v1/interest', step6.main, []),
        # The stopped task stays DEACTIVATING while the ALB drains it (300s by default),
        # so its final STOPPED status and exit code are collected last.
        ('Step 3b: stopped task final status', step3.main, ['--wait-for-stopped']),
        ('Step 7: incident report', step7.main, []),
    ]
    results, code = [], 0
    for title, run, step_args in steps:
        print(f"\n{'=' * 12} {title} {'=' * 12}")
        code = c.run_step(title, run, step_args)
        results.append((title, code))
        if code:
            print(f'{title} did not complete; fix the issue and re-run that step.', file=sys.stderr)
            break

    print('\n' + '=' * 12 + ' Summary ' + '=' * 12)
    for title, step_code in results:
        print(f"  {'PASSED' if step_code == 0 else 'FAIL  '}  {title}")
    for title, _, _ in steps[len(results):]:
        print(f'  SKIPPED {title}')
    return code


if __name__ == '__main__':
    sys.exit(c.run_step('Failure exercise (all steps)', main))
