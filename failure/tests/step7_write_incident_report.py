"""Failure exercise step 7: draft the incident report from the recorded evidence.

README step: "Write a 5-10 sentence incident report explaining desired state
reconciliation, ALB health and recovery."

Reads failure/evidence/state.json (written by steps 1-6) and writes
failure/evidence/incident_report.md. The report has a timeline, the ECS
service events, and a 9-sentence narrative built from the facts recorded in
this run. Times that no step saw happen directly are labelled as upper bounds
instead of being presented as exact.

The generated summary is a DRAFT: check it against your console observations
and rewrite it in your own words. Put your version in a text file and pass
--summary-file PATH; the report is then rebuilt around your paragraph, with the
same run details, timeline, events and evidence tables (all column-aligned).
Re-running without --summary-file overwrites the report with the draft again.
"""
import argparse
import re
import sys
from pathlib import Path

import common as c


def hms(value):
    dt = c.parse_time(value)
    return dt.strftime('%H:%M:%S UTC') if dt else 'n/a'


def since_stop(state, key):
    return c.fmt_duration(c.seconds_between(state.get('stop_requested_at'), state.get(key)))


def narrative(state):
    hc = state.get('health_check') or {}
    drain = c.deregistration_delay(state)
    survivors = ', '.join(state.get('survivor_task_ids', [])) or 'n/a'
    exit_codes = ', '.join(str(x) for x in state.get('stopped_exit_codes', []) if x is not None)
    interest = state.get('interest_response') or {}

    stop_detail = f"stop code {state.get('stop_code') or 'n/a'}" + (f', container exit code {exit_codes}' if exit_codes else '')

    if state.get('survivor_stayed_healthy') is True:
        survivor_sentence = (f'The surviving task ({survivors}) stayed a healthy target throughout, so the ALB '
                             'kept routing requests to it and the service ran at reduced capacity instead of going down.')
    elif state.get('survivor_stayed_healthy') is False:
        survivor_sentence = (f'The surviving task ({survivors}) did NOT stay healthy the whole time (see the step 4 '
                             'timeline), so the endpoint may have been briefly unavailable.')
    else:
        survivor_sentence = f'The surviving task ({survivors}) was not monitored during the outage (step 4 not run).'

    drain_sentence = (f"The ALB deregistered the stopped task's IP {state.get('stopped_task_ip', 'n/a')} and drained "
                      f"its connections for up to {drain}s (the target group's deregistration delay), so new requests "
                      'went only to healthy targets')
    if state.get('stopped_at'):
        drain_sentence += (', and the task stayed in DEACTIVATING until draining finished, reaching STOPPED at '
                           f"{hms(state.get('stopped_at'))}, {since_stop(state, 'stopped_at')} after the stop.")
    else:
        drain_sentence += ', while the task itself stayed in DEACTIVATING until draining finished.'

    registered = (f"ECS registered it {since_stop(state, 'replacement_registered_at')} after the stop and "
                  if state.get('replacement_registered_at') else '')
    window = state.get('replacement_healthy_window')
    if state.get('replacement_healthy_exact') and window is not None:
        healthy_timing = (f"it was healthy within {c.fmt_duration(window)} of that, "
                          f"{since_stop(state, 'replacement_healthy_at')} after the stop")
    elif state.get('replacement_healthy_exact'):
        healthy_timing = f"it turned healthy about {since_stop(state, 'replacement_healthy_at')} after the stop"
    else:
        healthy_timing = (f"it was already healthy when first checked {since_stop(state, 'replacement_healthy_at')} "
                          'after the stop, which is only an upper bound')

    check_seconds = c.seconds_between(state.get('replacement_registered_at'), state.get('replacement_healthy_at'))
    to_register = c.seconds_between(state.get('stop_requested_at'), state.get('replacement_registered_at'))
    if state.get('replacement_healthy_exact') and check_seconds is not None and to_register is not None:
        cause_sentence = (f'Most of the recovery time ({c.fmt_duration(to_register)} to registration) was ECS starting '
                          'the replacement, Fargate provisioning it and pulling the image through the NAT gateway; '
                          f'the health check itself added only {c.fmt_duration(max(check_seconds, 0))}, and running '
                          'two tasks across two AZs is what kept one task serving while the replacement started.')
    else:
        cause_sentence = ('The recovery time is made up of ECS starting the replacement, Fargate provisioning it, '
                          'the image pull through the NAT gateway and the health check, and running two tasks '
                          'across two AZs is what kept one task serving while the replacement started.')

    if state.get('recovery_exact'):
        recovery_sentence = (f"The service was back to desired 2 / running 2 with two healthy targets at "
                             f"{hms(state.get('recovered_at'))}, a total recovery time of {since_stop(state, 'recovered_at')} "
                             'with no manual action beyond the stop itself.')
    else:
        recovery_sentence = (f"The service was back to desired 2 / running 2 with two healthy targets no later than "
                             f"{hms(state.get('recovered_at'))}, {since_stop(state, 'recovered_at')} after the stop (an "
                             'upper bound, since it had already recovered when first checked), with no manual action '
                             'beyond the stop itself.')

    sentences = [
        f"At {hms(state.get('stop_requested_at'))}, task {state.get('stopped_task_id', 'n/a')} in "
        f"{state.get('stopped_task_az', 'n/a')} of ECS service {state.get('service', 'n/a')} was deliberately stopped "
        f'with `ecs stop-task` ({stop_detail}) as a controlled failure exercise; the service itself was not '
        'modified or deleted.',

        'An ECS service stores a desired count (2), not a list of specific tasks, so the service scheduler saw '
        'actual state (1 running) differ from desired state (2) and started replacement task '
        f"{state.get('replacement_task_id', 'n/a')} at {hms(state.get('replacement_created_at'))}, "
        f"{since_stop(state, 'replacement_created_at')} after the stop; this desired-state reconciliation loop is "
        'what a one-off run-task does not have.',

        survivor_sentence,

        drain_sentence,

        f"The replacement received a new private IP {state.get('replacement_ip', 'n/a')} in "
        f"{state.get('replacement_az', 'n/a')} and ECS registered that IP in the target group, which must be of "
        'type ip because every Fargate awsvpc task gets its own network interface.',

        f'The ALB sent the new target no traffic until it passed the {hc.get("HealthCheckPath", "/ready")} health '
        f'check ({registered}{healthy_timing}); because /ready runs a real GnuCOBOL calculation, a '
        'healthy target shows the COBOL engine works, not just that the Python process is up.',

        recovery_sentence,

        f"After recovery, /ready returned {'ready' if state.get('ready_ok') else 'NOT ready'} and /v1/interest returned "
        f"interest {interest.get('interest', 'n/a')} / total {interest.get('total', 'n/a')} "
        f"({'matching' if state.get('interest_ok') else 'NOT matching'} the expected 100.00 / 1100.00).",

        cause_sentence,
    ]
    return ' '.join(sentences)


EVIDENCE_DESCRIPTIONS = {
    'step1_healthy_targets.json': 'Baseline: 2 running tasks, 2 healthy targets',
    'step1_healthy_targets.txt': 'Same baseline as a readable table',
    'step2_stop_task.json': 'stop-task request, stopped task and survivor',
    'step3_stop_reason_and_events.json': 'Stop code, stopped reason, first service events',
    'step3_stopped_task_final.json': 'Stopped task final status and exit code',
    'step4_replacement_and_registration.json': 'Replacement task and target timeline, full event text',
    'step5_steady_state.json': 'Recovered snapshot and recovery time',
    'step5_steady_state.txt': 'Same snapshot as a readable table',
    'step6_ready_and_interest.json': 'Post-recovery /ready, /v1/interest and /v1/info results',
}


def short_event(message, state):
    """Drop the long service name and target-group ARN so the events table stays readable."""
    text = re.sub(r'^\(service [^,)]+, (taskSet [^)]+)\)', r'Service (\1)', message)
    text = re.sub(r'^\(service [^)]+\)', 'Service', text)
    text = re.sub(r'\(target-group [^)]+\)', 'the target group', text)
    return ' '.join(text.split())


def build_report(state, events, summary=None):
    bound = lambda exact: '' if exact else ' (upper bound)'
    stop_at = state.get('stop_requested_at')
    since = lambda value: c.fmt_duration(c.seconds_between(stop_at, value)) if value else ''
    clock = lambda value: hms(value).replace(' UTC', '') if value else 'not recorded'
    rows = [
        ('Healthy baseline recorded (step 1)', state.get('baseline_at')),
        ('stop-task requested (step 2)', stop_at),
        ('Replacement task created', state.get('replacement_created_at')),
        ('Replacement target registered (ECS event)', state.get('replacement_registered_at')),
        ('Replacement task RUNNING', state.get('replacement_started_at')),
        ('Replacement target healthy' + bound(state.get('replacement_healthy_exact')), state.get('replacement_healthy_at')),
        ('Desired 2 / running 2, two healthy targets' + bound(state.get('recovery_exact')), state.get('recovered_at')),
        ('Post-recovery /ready and /v1/interest checks', state.get('post_checks_at')),
        ('Stopped task reached STOPPED (after draining)', state.get('stopped_at')),
    ]
    last = c.parse_time('9999-01-01T00:00:00+00:00')
    rows.sort(key=lambda r: c.parse_time(r[1]) or last)  # chronological; unrecorded rows last
    exit_codes = ', '.join(str(x) for x in state.get('stopped_exit_codes', []) if x is not None)
    stop_day = c.parse_time(stop_at)
    survivors = ', '.join(state.get('survivor_task_ids', [])) or 'n/a'
    if summary:
        banner = f'_Generated {c.iso(c.now())} from the recorded evidence in this folder._'
    else:
        banner = (f'_Draft generated {c.iso(c.now())} from recorded evidence. Rewrite the summary in your own '
                  'words before submitting, or pass `--summary-file`._')

    lines = [
        '# **Incident report: ECS service task stopped (Lab 02 failure exercise)**', '', banner, '',
        '---', '', '## **Run details**', '',
        c.md_table(['Field', 'Value'], [
            ['Date (UTC)', stop_day.strftime('%Y-%m-%d') if stop_day else 'n/a'],
            ['Stack / region', f'`{c.STACK}` / `{c.REGION}`'],
            ['ECS service', f"`{state.get('service', 'n/a')}`"],
            ['Stopped task', f"`{state.get('stopped_task_id', 'n/a')}` ({state.get('stopped_task_az', 'n/a')}, "
                             f"{state.get('stopped_task_ip', 'n/a')})"],
            ['Surviving task', f'`{survivors}`'],
            ['Replacement task', f"`{state.get('replacement_task_id', 'n/a')}` ({state.get('replacement_az', 'n/a')}, "
                                 f"{state.get('replacement_ip', 'n/a')})"],
            ['Recovery time', (since(state.get('recovered_at')) or 'n/a') + bound(state.get('recovery_exact'))],
        ]), '',
        '---', '', '## **Summary**', '', (summary or narrative(state)).strip(), '',
        '---', '', '## **Timeline (UTC)**', '',
        c.md_table(['Since stop', 'Time', 'Event'], [[since(v), clock(v), label] for label, v in rows]),
        '', '---', '', '## **ECS service events**', '',
    ]
    if events:
        ordered = sorted(events, key=lambda e: c.parse_time(e['at']))
        lines += [c.md_table(['Since stop', 'Time', 'Event'],
                             [[since(e['at']), clock(e['at']), short_event(e['message'], state)] for e in ordered]),
                  '', 'Service name and target-group ARN shortened; the full messages are in '
                      '`step4_replacement_and_registration.json`.']
    else:
        lines += ['None recorded; run step 4.']
    stopped_at = state.get('stopped_at')
    lines += [
        '', '---', '', '## **Stopped task**', '',
        c.md_table(['Field', 'Value'], [
            ['Task', f"`{state.get('stopped_task_id', 'n/a')}`"],
            ['Stop code', f"`{state.get('stop_code', 'n/a')}`"],
            ['Stopped reason', state.get('stopped_reason', 'n/a')],
            ['Stopped at', f'{clock(stopped_at)} UTC ({since(stopped_at)} after the stop)' if stopped_at else 'not recorded'],
            ['Container exit code', exit_codes or 'not captured (task was still draining)'],
        ]), '', '---', '', '## **Evidence files**', '',
    ]
    files = sorted(p.name for p in c.EVIDENCE_DIR.glob('step*'))
    lines.append(c.md_table(['File', 'Contents'], [[f'`{f}`', EVIDENCE_DESCRIPTIONS.get(f, '')] for f in files]))
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Draft the incident report from recorded evidence.')
    parser.add_argument('--output', type=Path, default=c.EVIDENCE_DIR / 'incident_report.md')
    parser.add_argument('--summary-file', type=Path,
                        help='use your own summary paragraph from this file instead of the generated draft')
    args = parser.parse_args(argv)
    summary = args.summary_file.read_text(encoding='utf-8') if args.summary_file else None

    state = c.require_state('stop_requested_at', 'steps 1-6')
    step4 = c.load_json('step4_replacement_and_registration') or c.load_json('step3_stop_reason_and_events') or {}
    events = step4.get('service_events', [])
    if not state.get('replacement_registered_at'):
        state['replacement_registered_at'] = c.registered_event_time(events)
    c.refine_timing(state)  # tighten upper bounds from AWS timestamps (also fixes older runs)

    missing = [k for k in ('replacement_task_id', 'recovered_at', 'post_checks_at') if k not in state]
    if missing:
        print(f'Warning: {missing} not recorded; run the earlier steps for a complete report.', file=sys.stderr)
    if not state.get('stopped_exit_codes'):
        print('Warning: container exit code not captured yet. Run\n'
              '  python failure/tests/step3_observe_stop_reason_and_events.py --wait-for-stopped\n'
              'and then this step again.', file=sys.stderr)

    report = build_report(state, events, summary)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report + '\n', encoding='utf-8')
    print(report)
    print(f'\nDraft report saved: {args.output}')
    return 0


if __name__ == '__main__':
    sys.exit(c.run_step('Step 7 - incident report', main))
