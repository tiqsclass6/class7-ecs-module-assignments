# **Incident report: ECS service task stopped (Lab 02 failure exercise)**

_Generated 2026-12-01T06:11:07+00:00 from the recorded evidence in this folder._

---

## **Run details**

| **Field**            | Value                                                         |
| -------------------- | ------------------------------------------------------------- |
| **Date (UTC)**       | 2026-11-28                                                    |
| **Stack / region**   | `seir-lab02-cobol` / `us-east-1`                              |
| **ECS service**      | `seir-lab02-cobol-Service-4mesqKK7kTQR`                       |
| **Stopped task**     | `5aaa2fcba57e4e209d84ed533fb58830` (us-east-1b, 10.72.12.201) |
| **Surviving task**   | `7383597ef4404ffbad09250a1254f71f`                            |
| **Replacement task** | `848bdf721003438a94f6b66bc37350ae` (us-east-1b, 10.72.12.164) |
| **Recovery time**    | 56s                                                           |

---

## **Summary**

At 01:47:51 UTC on 28 November 2026, I deliberately stopped task `5aaa2fcb` (us-east-1b, 10.72.12.201) of ECS service `seir-lab02-cobol-Service-4mesqKK7kTQR` with `aws ecs stop-task` as a controlled failure exercise; ECS recorded stop code `UserInitiated`, and I made no change to the service itself. Because an ECS service stores a desired count rather than a list of specific tasks, the scheduler saw 1 running task against a desired count of 2 and started replacement task `848bdf72` just 3 seconds later, which is the desired-state reconciliation that a one-off `run-task` does not provide. The surviving task `7383597e` in us-east-1a stayed a healthy target the whole time, so the ALB kept answering every request from it and the service ran at half capacity instead of going down. Twelve seconds after the stop, ECS deregistered the stopped task's IP, and the ALB sent it no new requests while draining it for the 300-second deregistration delay; the task reached `STOPPED` 6m 38s after the stop with container exit code 137, because the adapter has no SIGTERM handler and ECS killed it with SIGKILL after the 30-second stop timeout. The replacement received a new private IP, 10.72.12.164 in us-east-1b, and ECS registered it in the target group 41 seconds after the stop, which works because the target type is `ip` and every Fargate `awsvpc` task has its own network interface. The new target started in the `initial` state, and the ALB sent it no traffic until it passed the `/ready` health check, which runs a real GnuCOBOL calculation, so a healthy target proved the COBOL engine worked and not just that the Python process was running. The replacement reached `RUNNING` at 45 seconds, ECS reported a steady state at 50 seconds, and by 56 seconds the service was back to desired 2 / running 2 with two healthy targets, with no manual action beyond the stop itself. Afterwards, `/ready` returned `{"status": "ready"}`, `/v1/interest` returned the expected interest of 100.00 and total of 1100.00, and 12 `/v1/info` calls were split 6 and 6 between the surviving task and the replacement. Most of the 56-second recovery was ECS and Fargate provisioning the replacement task and pulling its image through the NAT gateway, while the health check itself added only about 15 seconds after registration.

---

## **Timeline (UTC)**

| **Since stop** | Time     | Event                                         |
| -------------- | -------- | --------------------------------------------- |
| **-28s**       | 01:47:23 | Healthy baseline recorded (step 1)            |
| **0s**         | 01:47:51 | stop-task requested (step 2)                  |
| **3s**         | 01:47:54 | Replacement task created                      |
| **41s**        | 01:48:32 | Replacement target registered (ECS event)     |
| **45s**        | 01:48:36 | Replacement task RUNNING                      |
| **56s**        | 01:48:47 | Replacement target healthy                    |
| **56s**        | 01:48:47 | Desired 2 / running 2, two healthy targets    |
| **1m 14s**     | 01:49:05 | Post-recovery /ready and /v1/interest checks  |
| **6m 38s**     | 01:54:29 | Stopped task reached STOPPED (after draining) |

---

## **ECS service events**

| **Since stop** | Time     | Event                                                                                    |
| -------------- | -------- | ---------------------------------------------------------------------------------------- |
| **3s**         | 01:47:54 | Service has started 1 tasks: (task 848bdf721003438a94f6b66bc37350ae).                    |
| **12s**        | 01:48:03 | Service (taskSet ecs-svc/7545361887145524484) has begun draining connections on 1 tasks. |
| **12s**        | 01:48:03 | Service deregistered 1 targets in the target group                                       |
| **41s**        | 01:48:32 | Service registered 1 targets in the target group                                         |
| **50s**        | 01:48:41 | Service has reached a steady state.                                                      |

Service name and target-group ARN shortened; the full messages are in `step4_replacement_and_registration.json`.

---

## **Stopped task**

| **Field**               | Value                                                         |
| ----------------------- | ------------------------------------------------------------- |
| **Task**                | `5aaa2fcba57e4e209d84ed533fb58830`                            |
| **Stop code**           | `UserInitiated`                                               |
| **Stopped reason**      | SEIR Lab02 failure exercise: student stopped one service task |
| **Stopped at**          | 01:54:29 UTC (6m 38s after the stop)                          |
| **Container exit code** | 137                                                           |

---

## **Evidence files**

| **File**                                      | Contents                                                |
| --------------------------------------------- | ------------------------------------------------------- |
| **`step1_healthy_targets.json`**              | Baseline: 2 running tasks, 2 healthy targets            |
| **`step1_healthy_targets.txt`**               | Same baseline as a readable table                       |
| **`step2_stop_task.json`**                    | stop-task request, stopped task and survivor            |
| **`step3_stop_reason_and_events.json`**       | Stop code, stopped reason, first service events         |
| **`step3_stopped_task_final.json`**           | Stopped task final status and exit code                 |
| **`step4_replacement_and_registration.json`** | Replacement task and target timeline, full event text   |
| **`step5_steady_state.json`**                 | Recovered snapshot and recovery time                    |
| **`step5_steady_state.txt`**                  | Same snapshot as a readable table                       |
| **`step6_ready_and_interest.json`**           | Post-recovery /ready, /v1/interest and /v1/info results |
