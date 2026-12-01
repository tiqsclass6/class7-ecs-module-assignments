# **Lab 02 failure exercise scripts**

These Python scripts automate **Step 5 - Failure exercise** from the main [**README**](../../README.md). Each `stepN_*.py` file matches one numbered step of that exercise. `run_failure_exercise.py` runs all of them in order.

> **Warning:** these scripts act on the **live** stack in whatever AWS account your CLI is logged into. Step 2 really stops an ECS task. Run them only in the instructor-approved lab sandbox, after `scripts/deploy.sh` has finished and both targets are healthy.

---

## **Files**

| File                                                | Exercise step                   | What it does                                           |
|-----------------------------------------------------|---------------------------------|--------------------------------------------------------|
| **`common.py`**                                     | Shared helpers                  | AWS CLI, HTTP, evidence, state and PASSED/FAIL helpers |
| **`step1_save_healthy_targets.py`**                 | 1. Save healthy targets         | Records the healthy two-target baseline                |
| **`step2_stop_one_task.py`**                        | 2. Stop one running task        | Calls `aws ecs stop-task` on one service task          |
| **`step3_observe_stop_reason_and_events.py`**       | 3. Stop reason and events       | Shows why the task stopped and the service events      |
| **`step4_observe_replacement_and_registration.py`** | 4. Replacement and registration | Watches the replacement task and target changes        |
| **`step5_wait_for_steady_state.py`**                | 5. Back to desired state        | Waits for 2 running tasks and 2 healthy targets        |
| **`step6_query_ready_and_interest.py`**             | 6. Query the endpoints          | Checks `/ready` and `/v1/interest` through the ALB     |
| **`step7_write_incident_report.py`**                | 7. Incident report              | Drafts `incident_report.md` from the evidence          |
| **`run_failure_exercise.py`**                       | All steps                       | Runs steps 1-7 in order and prints a summary           |
| **`test_adapter.py`**                               | Not part of the exercise        | Offline unit tests for the adapter's input validation  |

---

## **Requirements**

- Python 3.8 or newer. Only the standard library is used, so there is nothing to `pip install`.
- AWS CLI v2 on your `PATH`, logged in to the lab account (`aws sts get-caller-identity`).
- The deployed `seir-lab02-cobol` stack, with your current public IP in `ALLOWED_CIDR` so step 6 can reach the ALB.

The scripts call the AWS CLI (the same tool `scripts/deploy.sh` and `scripts/verify.sh` use) rather than boto3.

---

## **Quick start**

Run these from the repository root. On Windows the command is `python`; on macOS and Linux it is usually `python3`.

```bash
export AWS_REGION=us-east-1
export STACK_NAME=seir-lab02-cobol

# Whole exercise, asks you to type STOP before stopping a task
python failure/tests/run_failure_exercise.py

# Or one step at a time. Run 2, 3 and 4 back to back: the replacement task
# can be healthy about 1 minute after the stop.
python failure/tests/step1_save_healthy_targets.py
python failure/tests/step2_stop_one_task.py
python failure/tests/step3_observe_stop_reason_and_events.py
python failure/tests/step4_observe_replacement_and_registration.py
python failure/tests/step5_wait_for_steady_state.py
python failure/tests/step6_query_ready_and_interest.py
python failure/tests/step3_observe_stop_reason_and_events.py --wait-for-stopped
python failure/tests/step7_write_incident_report.py
```

Every script accepts `--help`. `run_failure_exercise.py` runs the steps in the order shown above. Step 1 runs with `--wait 600`, so it waits up to 10 minutes for a healthy baseline. The whole run takes about 7-8 minutes, most of it the stopped task draining.

---

## **What each step does**

**Step 1 - `step1_save_healthy_targets.py`.** A script can't screenshot the AWS console, so this saves the same facts as text and JSON: desired and running counts, each task's AZ and private IP, and target-group health. It also starts a new run by resetting `state.json`. Take the console screenshot as well if your instructor requires one (EC2 > Target Groups > Targets).

**Step 2 - `step2_stop_one_task.py`.** Stops one task with `aws ecs stop-task`, the same as the console's Stop button. It never calls `update-service` or `delete-service`, so the service keeps desired count 2. It refuses to run unless two tasks are running and healthy, so one healthy task always survives. It asks you to type `STOP` unless you pass `--yes`.

**Step 3 - `step3_observe_stop_reason_and_events.py`.** A stopped service task doesn't reach `STOPPED` right away. It passes through these statuses:

- `DEACTIVATING` while ECS deregisters its target and the ALB drains it. This lasts up to the target group's deregistration delay, 300 seconds by default, plus the time before deregistration starts.
- `STOPPING` while the container shuts down, which includes the 30-second stop timeout.
- `DEPROVISIONING` briefly, while the network interface is removed.
- `STOPPED`, with an exit code. This was about 7 minutes after the stop in the 2026-11-15 run.

So step 3 runs in two passes:

- **Quick pass (default), right after step 2.** Prints the stop code (`UserInitiated`), the stopped reason and the service events, then returns in seconds so step 4 can watch the replacement start live.
- **`--wait-for-stopped` pass, after step 6.** Waits for `STOPPED` and records the container exit code for the report. Expect exit code 137: the adapter runs as PID 1 without a SIGTERM handler, so ECS waits out the 30-second stop timeout and then sends SIGKILL.

**Step 4 - `step4_observe_replacement_and_registration.py`.** Prints each change as it happens:

- the replacement task moving from `PROVISIONING` to `RUNNING`, with its new IP and AZ;
- the new IP registering in the target group and turning `healthy`;
- the stopped task's status, and its IP draining and then being deregistered.

The new IP can turn healthy within seconds of registering, so you may never see it as `initial`.

Step 4 also records whether the surviving task stayed healthy the whole time. It takes the registration time from the ECS event and the healthy time from its own polling. When it first sees the target already healthy, the healthy time is pinned between the registration event and that first sighting. See [**Exact times vs upper bounds**](#exact-times-vs-upper-bounds).

**Step 5 - `step5_wait_for_steady_state.py`.** Waits for desired 2, running 2, pending 0 and two healthy targets, then saves a final snapshot and the recovery time measured from the stop request. The old IP can stay listed as `draining` for up to 300 seconds (the default deregistration delay). That doesn't count against recovery unless you pass `--wait-for-drain`.

**Step 6 - `step6_query_ready_and_interest.py`.** Calls `GET /ready` (expects `{"status": "ready"}`) and `POST /v1/interest` with principal 1000.00 at 5.00% for 2 years (expects interest 100.00, total 1100.00). It then calls `/v1/info` several times to show which task hostnames answer. A short sample doesn't guarantee both tasks appear.

**Step 7 - `step7_write_incident_report.py`.** Builds `incident_report.md` from the recorded run: a 9-sentence summary covering desired-state reconciliation, ALB health and recovery, plus a timeline table, the ECS service events and a list of evidence files. All its tables are column-aligned. The summary is a **draft**: check it against what you saw in the console and rewrite it in your own words. Then save your paragraph to a text file and run step 7 with `--summary-file PATH`. That rebuilds the report around your version.

---

## **PASSED / FAIL result**

Every script ends with one result line, and its exit code matches it (0 for PASSED, non-zero for FAIL):

```text
Step 2 - stop one task: PASSED
Step 2 - stop one task: FAIL (exit 1)
```

| Script                       | PASSED when                                | FAIL when                                     |
|------------------------------|--------------------------------------------|-----------------------------------------------|
| **step1**                    | desired 2, running 2, 2 healthy targets    | baseline not healthy (after `--wait`)         |
| **step2**                    | stop-task accepted for one task            | no baseline, safety check refuses, no `STOP`  |
| **step3**                    | stop code and reason are recorded          | no stop code within `--timeout`, task expired |
| **step3 --wait-for-stopped** | stopped task reaches `STOPPED`             | still draining at `--timeout`                 |
| **step4**                    | replacement `RUNNING` and target healthy   | no replacement or not healthy at `--timeout`  |
| **step5**                    | 2 running, 0 pending, 2 healthy targets    | not recovered at `--timeout`                  |
| **step6**                    | `/ready` and `/v1/interest` match expected | wrong values, HTTP error or no response       |
| **step7**                    | report written                             | no recorded run in `state.json`               |
| **run_failure_exercise**     | all 8 steps passed                         | any step failed (later steps are SKIPPED)     |

`run_failure_exercise.py` stops at the first failing step and prints a summary like this:

```text
============ Summary ============
  PASSED  Step 1: save healthy targets
  PASSED  Step 2: stop one task
  FAIL    Step 3: stop reason and service events
  SKIPPED Step 4: replacement and target registration
  ...
```

After fixing the problem, re-run the failed step on its own. Its state from the earlier steps is still in `state.json`. To start over completely, run step 1 again.

---

## **Exact times vs upper bounds**

Target health has no timestamps in AWS. The ECS event times (task created, target registered, task RUNNING) are always exact, but the healthy time has to be pinned down another way:

- **Step 4 sees the target before it's healthy:** the healthy time is when step 4 first sees `healthy`, accurate to its polling interval.
- **Step 4 first sees it already healthy, within 20 seconds of the ECS "registered" event:** a target can't be healthy before it's registered, so the healthy time is pinned between those two moments. In the 2026-11-15 run this window was 2 seconds.
- **Recovery:** if the survivor stayed healthy, recovery is the later of "replacement healthy" and "replacement RUNNING". Step 5 and step 7 use that even when step 5 only checks afterwards.
- **Step 4 starts minutes late:** the exact moment can't be recovered. The script reports its own check time as an **upper bound** ("healthy by ...", "recovered within ..."), and the report's timeline marks those rows `(upper bound)`.

Step 7 re-applies these rules every time it runs. Re-running it on an older run's evidence can therefore tighten that run's report as well.

To avoid upper bounds, run steps 2, 3 and 4 back to back, or use `run_failure_exercise.py`.

---

## **Options**

| Script                   | Option                | Default      | Meaning                                |
|--------------------------|-----------------------|--------------|----------------------------------------|
| **step1**                | `--wait SECONDS`      | `0`          | Keep polling for a healthy baseline    |
| **step2**                | `--task-id ID`        | first task   | Task ID (or unique prefix) to stop     |
| **step2**                | `--yes`               | off          | Skip the `STOP` confirmation prompt    |
| **step3**                | `--wait-for-stopped`  | off          | Wait for `STOPPED` and the exit code   |
| **step3**                | `--timeout SECONDS`   | `60` / `570` | Quick pass / `--wait-for-stopped` pass |
| **step4**                | `--timeout SECONDS`   | `900`        | How long to keep watching              |
| **step4**                | `--interval SECONDS`  | `10`         | Seconds between polls                  |
| **step5**                | `--timeout SECONDS`   | `900`        | How long to wait for recovery          |
| **step5**                | `--interval SECONDS`  | `15`         | Seconds between polls                  |
| **step5**                | `--wait-for-drain`    | off          | Also wait for the draining IP to leave |
| **step6**                | `--info-calls N`      | `12`         | Number of `/v1/info` calls             |
| **step7**                | `--output PATH`       | see below    | Where to write the report              |
| **step7**                | `--summary-file PATH` | off          | Use your own summary paragraph         |
| **run_failure_exercise** | `--yes`               | off          | Passed to step 2 (no prompt)           |

The default report path is `failure/evidence/incident_report.md`.

---

## **Environment variables**

| Variable           | Default            | Used for                                    |
|--------------------|--------------------|---------------------------------------------|
| **`AWS_REGION`**   | `us-east-1`        | Region for every AWS CLI call               |
| **`STACK_NAME`**   | `seir-lab02-cobol` | CloudFormation stack to read outputs from   |
| **`EVIDENCE_DIR`** | `failure/evidence` | Where evidence and `state.json` are written |

`AWS_REGION` and `STACK_NAME` have the same defaults as `scripts/deploy.sh`, so you can use the same exports for both.

---

## **Evidence files**

Everything is written to `failure/evidence/`. Use these files as submission evidence alongside your console screenshots.

| File                                          | Written by | Contents                                          |
|-----------------------------------------------|------------|---------------------------------------------------|
| **`state.json`**                              | steps 1-6  | Values passed between steps (reset by step 1)     |
| **`step1_healthy_targets.txt/.json`**         | step1      | Baseline tasks and target health                  |
| **`step2_stop_task.json`**                    | step2      | Stopped task, survivors, stop time                |
| **`step3_stop_reason_and_events.json`**       | step3      | Stop code, reason, status so far, events          |
| **`step3_stopped_task_final.json`**           | step3      | Final status and exit code (`--wait-for-stopped`) |
| **`step4_replacement_and_registration.json`** | step4      | Timeline of task and target changes               |
| **`step5_steady_state.txt/.json`**            | step5      | Final snapshot and recovery time                  |
| **`step6_ready_and_interest.json`**           | step6      | Endpoint responses and `/v1/info` hosts           |
| **`incident_report.md`**                      | step7      | Draft incident report                             |

---

## **Notes**

- **Not unit tests:** none of the step scripts are named `test_*.py`, so `python -m unittest discover -s failure/tests` never runs them by accident. It runs only `test_adapter.py`, the repository's offline unit tests, which need no AWS access. Run it from the repository root so `app.server` imports.
- **Stopped-task retention:** ECS keeps stopped tasks visible for only about an hour. Run step 3 soon after step 2.
- **No HTTP response in step 6:** your public IP has probably changed and no longer matches `ALLOWED_CIDR`. See the troubleshooting table in the main README.
- **Not covered:** the instructor's "extra failure" (a broken COBOL image where `/health` passes but `/ready` fails) needs a separate image and isn't scripted here.
- **Clean up:** when you're finished, run `bash scripts/cleanup.sh` so the NAT gateway, ALB and Fargate tasks stop costing money.
