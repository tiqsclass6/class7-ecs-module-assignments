"""Shared helpers for the Lab 02 failure-exercise scripts in this folder.

The scripts reach the deployed stack through the AWS CLI (the same tool that
scripts/deploy.sh and scripts/verify.sh use) and the ALB endpoint through
urllib, so they need only the Python standard library.

Each step saves evidence under failure/evidence/ and records what later steps
need in failure/evidence/state.json. Step 1 starts a fresh state file.

Environment variables (same defaults as scripts/*.sh):
  AWS_REGION    default us-east-1
  STACK_NAME    default seir-lab02-cobol
  EVIDENCE_DIR  default failure/evidence
"""
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

REGION = os.environ.get('AWS_REGION', 'us-east-1')
STACK = os.environ.get('STACK_NAME', 'seir-lab02-cobol')
EVIDENCE_DIR = Path(os.environ.get('EVIDENCE_DIR', Path(__file__).resolve().parents[1] / 'evidence'))
STATE_FILE = EVIDENCE_DIR / 'state.json'

EXPECTED_TASKS = 2
# Local clock vs AWS clock: look this far before our recorded stop time when
# filtering AWS-timestamped service events.
CLOCK_SKEW = timedelta(seconds=60)
# ECS default container stopTimeout (the task definition doesn't set one).
STOP_TIMEOUT_SECONDS = 30
# ALB default, used when the target group attribute can't be read.
DEFAULT_DEREGISTRATION_DELAY = 300
# A target can't be healthy before ECS registers it. If step 4 first sees the
# replacement already healthy within this many seconds of the "registered"
# event, the healthy time is pinned to that window: as precise as watching
# the transition (step 4 polls every ~10s plus CLI time).
HEALTHY_WINDOW_MAX = 20

INTEREST_REQUEST = {'principal': '1000.00', 'annual_rate_percent': '5.00', 'years': 2}
INTEREST_EXPECTED = {'interest': '100.00', 'total': '1100.00'}


# --------------------------------------------------------------------------- time

def now():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec='seconds') if dt else None


def parse_time(value):
    """Parse the timestamps AWS CLI v2 prints (ISO 8601 or epoch seconds)."""
    if value is None or value == '':
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, timezone.utc)
    text = str(value).strip()
    if re.fullmatch(r'\d+(\.\d+)?', text):
        return datetime.fromtimestamp(float(text), timezone.utc)
    text = text.replace('Z', '+00:00')
    match = re.match(r'^(.*T\d{2}:\d{2}:\d{2})(\.\d+)?(.*)$', text)
    if match and match.group(2):  # normalise fractional seconds to 6 digits
        text = match.group(1) + match.group(2)[:7].ljust(7, '0') + match.group(3)
    dt = datetime.fromisoformat(text)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def norm_time(value):
    return iso(parse_time(value))


def seconds_between(start, end):
    a, b = parse_time(start), parse_time(end)
    return None if a is None or b is None else (b - a).total_seconds()


def fmt_duration(seconds):
    if seconds is None:
        return 'n/a'
    seconds = int(round(seconds))
    return f'{seconds // 60}m {seconds % 60:02d}s' if seconds >= 60 else f'{seconds}s'


def log(message):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}", flush=True)


# --------------------------------------------------------------------------- AWS

def aws(*args):
    """Run an AWS CLI command and return its parsed JSON output."""
    exe = shutil.which('aws')
    if exe is None:
        sys.exit('AWS CLI v2 not found on PATH (see README prerequisites).')
    env = dict(os.environ, AWS_PAGER='', AWS_CLI_OUTPUT_ENCODING='utf-8')
    proc = subprocess.run([exe, *args, '--region', REGION, '--output', 'json'],
                          capture_output=True, encoding='utf-8', errors='replace', env=env)
    if proc.returncode != 0:
        sys.exit(f"aws {' '.join(args[:2])} failed:\n{proc.stderr.strip()}")
    return json.loads(proc.stdout) if proc.stdout.strip() else {}


def stack_outputs():
    stack = aws('cloudformation', 'describe-stacks', '--stack-name', STACK)['Stacks'][0]
    outputs = {o['OutputKey']: o['OutputValue'] for o in stack.get('Outputs', [])}
    missing = {'Endpoint', 'ClusterName', 'ServiceName', 'TargetGroupArn'} - outputs.keys()
    if missing:
        sys.exit(f'Stack {STACK} ({stack.get("StackStatus")}) is missing outputs {sorted(missing)}; '
                 'has scripts/deploy.sh finished?')
    return outputs


def describe_service(out):
    return aws('ecs', 'describe-services', '--cluster', out['ClusterName'],
               '--services', out['ServiceName'])['services'][0]


def service_counts(svc):
    return {'service': svc.get('serviceName'), 'status': svc.get('status'),
            'desired': svc.get('desiredCount'), 'running': svc.get('runningCount'),
            'pending': svc.get('pendingCount'),
            'task_definition': svc.get('taskDefinition', '').rsplit('/', 1)[-1]}


def service_events(svc, since=None):
    """Service events (oldest first), optionally only those at/after `since`."""
    events = []
    for event in svc.get('events', []):
        at = parse_time(event.get('createdAt'))
        if since is None or (at and at >= since):
            events.append({'at': iso(at), 'message': event.get('message', '')})
    return sorted(events, key=lambda e: e['at'] or '')


def describe_tasks(out, arns):
    if not arns:
        return []
    return aws('ecs', 'describe-tasks', '--cluster', out['ClusterName'], '--tasks', *arns).get('tasks', [])


def list_tasks(out, desired_status='RUNNING'):
    """Tasks of the service with this desired status (RUNNING also covers PENDING/PROVISIONING)."""
    arns = aws('ecs', 'list-tasks', '--cluster', out['ClusterName'], '--service-name',
               out['ServiceName'], '--desired-status', desired_status).get('taskArns', [])
    return describe_tasks(out, arns)


def task_ip(task):
    for attachment in task.get('attachments', []):
        for detail in attachment.get('details', []):
            if detail.get('name') == 'privateIPv4Address':
                return detail.get('value')
    return None


def task_summary(task):
    return {
        'task_id': task['taskArn'].rsplit('/', 1)[-1],
        'task_arn': task['taskArn'],
        'last_status': task.get('lastStatus'),
        'desired_status': task.get('desiredStatus'),
        'az': task.get('availabilityZone'),
        'ip': task_ip(task),
        'task_definition': task.get('taskDefinitionArn', '').rsplit('/', 1)[-1],
        'created_at': norm_time(task.get('createdAt')),
        'started_at': norm_time(task.get('startedAt')),
        'stopping_at': norm_time(task.get('stoppingAt')),
        'stopped_at': norm_time(task.get('stoppedAt')),
        'stop_code': task.get('stopCode'),
        'stopped_reason': task.get('stoppedReason'),
        'containers': [{'name': ct.get('name'), 'last_status': ct.get('lastStatus'),
                        'exit_code': ct.get('exitCode'), 'reason': ct.get('reason')}
                       for ct in task.get('containers', [])],
    }


def target_health(out):
    data = aws('elbv2', 'describe-target-health', '--target-group-arn', out['TargetGroupArn'])
    return [{'ip': d['Target']['Id'], 'port': d['Target'].get('Port'),
             'az': d['Target'].get('AvailabilityZone'), 'state': d['TargetHealth'].get('State'),
             'reason': d['TargetHealth'].get('Reason', ''),
             'description': d['TargetHealth'].get('Description', '')}
            for d in data.get('TargetHealthDescriptions', [])]


def health_check_config(out):
    tg = aws('elbv2', 'describe-target-groups', '--target-group-arns', out['TargetGroupArn'])['TargetGroups'][0]
    keys = ('HealthCheckPath', 'HealthCheckIntervalSeconds', 'HealthCheckTimeoutSeconds',
            'HealthyThresholdCount', 'UnhealthyThresholdCount')
    config = {k: tg.get(k) for k in keys}
    attrs = aws('elbv2', 'describe-target-group-attributes', '--target-group-arn', out['TargetGroupArn'])
    delay = next((a.get('Value') for a in attrs.get('Attributes', [])
                  if a.get('Key') == 'deregistration_delay.timeout_seconds'), None)
    config['DeregistrationDelaySeconds'] = int(delay) if delay else DEFAULT_DEREGISTRATION_DELAY
    return config


def deregistration_delay(state):
    return (state.get('health_check') or {}).get('DeregistrationDelaySeconds') or DEFAULT_DEREGISTRATION_DELAY


def registered_event_time(events):
    """AWS time of the first 'registered N targets' service event (not 'deregistered')."""
    return next((e['at'] for e in events if re.search(r'\bregistered \d+ targets', e['message'])), None)


def registration_window(registered_at, healthy_seen_at):
    """Seconds between ECS registering the target and first seeing it healthy, if that
    pins the healthy time closely enough (see HEALTHY_WINDOW_MAX); otherwise None."""
    gap = seconds_between(registered_at, healthy_seen_at)
    if gap is None or not -5 <= gap <= HEALTHY_WINDOW_MAX:  # small negative = local clock skew
        return None
    return max(gap, 0.0)


def refine_timing(state):
    """Tighten upper bounds in a recorded run using AWS timestamps (mutates and returns state).

    1. Replacement healthy: it can't be healthy before the ECS "registered" event, so
       if step 4 first saw it healthy shortly after that event, the time is pinned.
    2. Recovery: with the survivor healthy throughout, the service was back at
       desired 2 / running 2 / 2 healthy at the later of "replacement healthy" and
       "replacement RUNNING" (both AWS-side or pinned times).
    """
    healthy_at = state.get('replacement_healthy_at')
    if not state.get('replacement_healthy_exact'):
        window = registration_window(state.get('replacement_registered_at'), healthy_at)
        if window is not None:
            state['replacement_healthy_exact'] = True
            state['replacement_healthy_window'] = window
    if not state.get('recovery_exact') and state.get('replacement_healthy_exact') and state.get('survivor_stayed_healthy'):
        times = [t for t in (healthy_at, state.get('replacement_started_at')) if parse_time(t)]
        if times:
            inferred = max(times, key=parse_time)
            observed = state.get('recovered_at')
            if not observed or parse_time(inferred) <= parse_time(observed):
                state['recovered_at'] = inferred
                state['recovery_exact'] = True
                state['recovery_seconds'] = seconds_between(state.get('stop_requested_at'), inferred)
    return state


# --------------------------------------------------------------------------- HTTP

def _as_dict(raw):
    text = raw.decode('utf-8', errors='replace')
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return {'raw': text[:300]}
    return data if isinstance(data, dict) else {'value': data}


def http(method, url, body=None, timeout=10):
    """Return (status_code, json_dict). status_code is None if the request never got a response."""
    data = json.dumps(body).encode('utf-8') if body is not None else None
    headers = {'Content-Type': 'application/json'} if data else {}
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            return resp.status, _as_dict(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, _as_dict(exc.read())
    except (urllib.error.URLError, OSError) as exc:
        return None, {'error': str(getattr(exc, 'reason', exc))}


# --------------------------------------------------------------------------- evidence / state

def _write(path, text):
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    return path


def save_json(name, data):
    path = _write(EVIDENCE_DIR / f'{name}.json', json.dumps(data, indent=2, default=str) + '\n')
    print(f'Evidence saved: {path}')
    return path


def save_text(name, text, suffix='.txt'):
    path = _write(EVIDENCE_DIR / f'{name}{suffix}', text.rstrip() + '\n')
    print(f'Evidence saved: {path}')
    return path


def load_json(name):
    path = EVIDENCE_DIR / f'{name}.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None


def load_state():
    return json.loads(STATE_FILE.read_text(encoding='utf-8')) if STATE_FILE.exists() else {}


def start_run(**values):
    """Begin a new exercise run, discarding state from any earlier run."""
    _write(STATE_FILE, json.dumps(values, indent=2, default=str) + '\n')


def update_state(**values):
    state = load_state()
    state.update(values)
    _write(STATE_FILE, json.dumps(state, indent=2, default=str) + '\n')
    return state


def require_state(key, earlier_step):
    state = load_state()
    if key not in state:
        sys.exit(f"Nothing recorded for '{key}' in {STATE_FILE}. Run {earlier_step} first.")
    return state


# --------------------------------------------------------------------------- result line

def run_step(label, main, argv=None):
    """Run a step's main(), print a final PASSED/FAIL line, and return its exit code.

    Early exits via sys.exit('message') count as FAIL, so every run ends with
    exactly one result line.
    """
    try:
        code = main(argv)
    except SystemExit as exc:
        if isinstance(exc.code, str):
            print(exc.code, file=sys.stderr)
            code = 1
        else:
            code = exc.code
    except KeyboardInterrupt:
        print('\nInterrupted.', file=sys.stderr)
        code = 130
    code = code or 0
    sys.stderr.flush()
    print(f'\n{label}: ' + ('PASSED' if code == 0 else f'FAIL (exit {code})'), flush=True)
    return code


# --------------------------------------------------------------------------- output

def table(headers, rows):
    rows = [['' if v is None else str(v) for v in row] for row in rows]
    widths = [max([len(h)] + [len(r[i]) for r in rows]) for i, h in enumerate(headers)]
    line = lambda cells: '  '.join(c.ljust(w) for c, w in zip(cells, widths)).rstrip()
    return '\n'.join([line(headers), line(['-' * w for w in widths])] + [line(r) for r in rows])


def md_table(headers, rows):
    """Markdown table with every column padded so the pipes line up in plain text too; first column bold."""
    rows = [['' if v is None else str(v).replace('|', '\\|') for v in row] for row in rows]
    # House style: the first cell of every body row is bold.
    rows = [([f'**{r[0]}**'] if r[0] else ['']) + r[1:] if r else r for r in rows]
    widths = [max([len(h)] + [len(r[i]) for r in rows]) for i, h in enumerate(headers)]
    line = lambda cells: '| ' + ' | '.join(c.ljust(w) for c, w in zip(cells, widths)) + ' |'
    return '\n'.join([line(headers), '|' + '|'.join('-' * (w + 2) for w in widths) + '|'] + [line(r) for r in rows])


def render_snapshot(svc, tasks, targets):
    counts = service_counts(svc)
    return '\n'.join([
        f'Captured {iso(now())}  stack={STACK}  region={REGION}',
        f"Service {counts['service']}: desired={counts['desired']} running={counts['running']} "
        f"pending={counts['pending']}  ({counts['task_definition']})",
        '',
        'ECS tasks:',
        table(['task', 'status', 'az', 'ip', 'started'],
              [[t['task_id'], t['last_status'], t['az'], t['ip'], t['started_at']] for t in tasks]),
        '',
        'Target group health:',
        table(['ip', 'az', 'state', 'reason'],
              [[t['ip'], t['az'], t['state'], t['reason']] for t in targets]),
    ])
