# **Lab 02 screenshots**

Console screenshots for the Lab 02 submission. All of them come from the 2026-11-15 run: stack created 20:31 UTC, failure exercise 20:52-20:59 UTC, stack deleted afterwards. [**docs/RUNBOOK.md**](../RUNBOOK.md) shows each one at the step where it was taken.

Each slot started as a grey **SCREENSHOT PENDING** placeholder that was overwritten with the real screenshot. A `_pt2` file is a second view of the same moment.

| #      | File                               | Runbook section | Shows                                                                         | Status |
|--------|------------------------------------|-----------------|-------------------------------------------------------------------------------|--------|
| **01** | `01_service_desired_2.png`         | 4.2             | Cluster Services tab: 2/2 tasks running, deployment Completed                 | Done   |
| **02** | `02_targets_healthy.png`           | 4.2             | Target group: 10.72.12.7 (us-east-1b) and 10.72.11.32 (us-east-1a) healthy    | Done   |
| **03** | `03_tasks_by_az.png`               | 4.2             | Tasks `c2e7a9f2...` (us-east-1a) and `a3bde038...` (us-east-1b) running       | Done   |
| **04** | `04_cloudwatch_logs.png`           | 4.2             | Adapter log records in CloudWatch (ALB `/ready` health checks)                | Done   |
| **05** | `05_ecr_image.png`                 | 4.2             | ECR image index `20261115203053` plus image and attestation entries           | Done   |
| **06** | `06_failure_baseline.png`          | 5               | Both targets healthy just before the stop                                     | Done   |
| **07** | `07_stopped_task_reason.png`       | 5               | Tasks list: `a3bde038...` Deactivating, desired status Stopped                | Done   |
| **07** | `07_stopped_task_reason_pt2.png`   | 5               | Task details: "Task is stopping" with the stopped reason                      | Done   |
| **08** | `08_replacement_starting.png`      | 5               | Tasks list: replacement `d5e7d2f4...` (10.72.12.149) next to the old task     | Done   |
| **08** | `08_replacement_starting_pt2.png`  | 5               | Targets: new IP 10.72.12.149 healthy, old IP 10.72.12.7 draining              | Done   |
| **09** | `09_recovered.png`                 | 5               | Service back to 2/2 tasks running, deployment Completed                       | Done   |
| **10** | `10_service_events.png`            | 5               | Events: draining, deregistered, started 1 task, registered, steady state      | Done   |
| **11** | `11_stopped_task_exit_137.png`     | 5               | Tasks list (Stopped filter): `a3bde038...` Stopped                            | Done   |
| **11** | `11_stopped_task_exit_137_pt2.png` | 5               | Task details: stopped 20:59:40Z, `cobol-adapter` exit code 137                | Done   |
| **12** | `12_cleanup_stack_deleted.png`     | 7               | CloudFormation (Deleted filter): stack created 12:31:11 PST `DELETE_COMPLETE` | Done   |

Notes:

- **Screenshot 04** shows the ALB's `/ready` health-check records, which make up most of the log. The `/v1/` request records from `verify.sh` are in [**`evidence/04_logs.txt`**](../../evidence/04_logs.txt).
- **Screenshot 12** also lists earlier deleted stacks from this account. The highlighted row is this run's stack.
- **Redacted account ID:** the 12-digit AWS account ID inside every ARN (Cluster ARN, target group ARN and Task ARN in screenshots 01-03 and 06-11) is blurred out. Resource names, private IPs and task IDs are left visible because the stack has been deleted and they identify nothing outside the lab. Blur the account ID in any screenshot you add later.
