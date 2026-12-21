# **Lab 02 runbook**

This runbook takes you through SEIR Foundations Module 3 Lab 02 from start to finish:

1. Test locally.
2. Deploy the two-task ECS Fargate service.
3. Verify it.
4. Run the failure exercise.
5. Clean up.
6. Hand in the evidence.

The main [**README**](../README.md) explains the concepts. This file gives the exact commands, the output to expect, and where each piece of evidence comes from.

> **Cost:** from the moment `deploy.sh` creates the stack until `cleanup.sh` finishes, the NAT gateway, the ALB and two Fargate tasks are all billed by the hour. Try to finish deploy, verify, the failure exercise and cleanup in one sitting. Allow about 1 to 1.5 hours for that.
>
> **Security:** the ALB uses plain HTTP and only allows your own public IP. Use synthetic data only.

---

## **Contents**

0. [**Before you start**](#0-before-you-start)
1. [**Local tests and container**](#1-local-tests-and-container)
2. [**Account, region and allowlisted IP**](#2-account-region-and-allowlisted-ip)
3. [**Deploy**](#3-deploy)
4. [**Verify and collect evidence**](#4-verify-and-collect-evidence)
5. [**Failure exercise**](#5-failure-exercise)
6. [**Extra failure (instructor only)**](#6-extra-failure-instructor-only)
7. [**Cleanup and confirm**](#7-cleanup-and-confirm)
8. [**Submission checklist**](#8-submission-checklist)
9. [**Troubleshooting**](#9-troubleshooting)
10. [**Discussion notes**](#10-discussion-notes)

---

## **0. Before you start**

Run every command in this runbook from the **repository root** in a bash shell: Git Bash or MSYS2 on Windows, or Terminal on macOS and Linux. Don't use PowerShell, which handles `curl`, quoting and `export` differently.

The commands use `python`, which is the right name on Windows. On macOS and Linux, type `python3` instead.

Check your tools:

| **Tool**         | Check command                 | Expect                                 |
| ---------------- | ----------------------------- | -------------------------------------- |
| **AWS CLI v2**   | `aws --version`               | `aws-cli/2.x`                          |
| **AWS login**    | `aws sts get-caller-identity` | Your lab sandbox account ID            |
| **Docker**       | `docker info`                 | Server section with `OSType: linux`    |
| **Python 3.8+**  | `python --version`            | `Python 3.8` or newer                  |
| **curl**         | `curl --version`              | Any version                            |
| **Region quota** | ask your instructor           | 1 NAT gateway, 1 EIP, 1 ALB, 2 Fargate |

If `aws sts get-caller-identity` shows a different account from your sandbox, fix your profile before going on (for example `export AWS_PROFILE=<sandbox profile>`). Everything after this point creates resources in whichever account that command reports.

Create the `evidence/` folder at the repository root. It holds the files you save in sections 1-4 and 7. Without it, every `| tee evidence/...` command prints `No such file or directory` and saves nothing, though the command itself still runs:

```bash
mkdir -p evidence
```

If you already ran the failure exercise once, move the old results aside so they aren't mixed in with the new run. The failure scripts write their own files to `failure/evidence/`:

```bash
[ -d failure/evidence ] && mv failure/evidence "failure/evidence_$(date +%Y%m%d%H%M%S)"
```

**Screenshots.** This runbook asks for 12 console screenshots, numbered 01-12, plus optional `_pt2` second views. Each one already has a placeholder image in [**`docs/images/`**](images/README.md) and appears in this runbook where you take it. Save each screenshot as a PNG **over its placeholder, with exactly the same file name**, and the runbook shows your screenshot instead of the placeholder. [**`docs/images/README.md`**](images/README.md) lists all 12 with their console paths.

---

## **1. Local tests and container**

**1.1 Unit tests.** These need no Docker or AWS.

```bash
python -m unittest discover -s failure/tests -v 2>&1 | tee evidence/01_unit_tests.txt
```

Expect `OK` on the last line.

**1.2 Build and run the image.** It is always built as `linux/amd64`, even on Apple Silicon.

```bash
docker build --platform linux/amd64 -t seir-cobol-lab02:local .
docker run --rm --platform linux/amd64 -p 127.0.0.1:8080:8080 seir-cobol-lab02:local
```

If `docker run` fails with `Bind for 127.0.0.1:8080 failed: port is already allocated`, another container (often one left over from an earlier session) still holds the port. Run `docker ps` to find it, stop it with `docker stop <name>`, then run the `docker run` line again.

After the build summary, `docker run` prints **nothing**. The terminal just sits there. That means the server is up and listening, not that it hung, because the adapter doesn't print a startup message. It logs one JSON line per request, so lines appear here once section 1.3 starts calling it.

Leave the container running. **1.3** Open a second terminal and `cd` to the repository root; a new Git Bash or MSYS2 window starts in your home folder. Then call each endpoint:

```bash
{
curl -s http://127.0.0.1:8080/health; echo
curl -s http://127.0.0.1:8080/ready; echo
curl -s -H 'Content-Type: application/json' \
  -d '{"principal":"1000.00","annual_rate_percent":"5.00","years":2}' \
  http://127.0.0.1:8080/v1/interest; echo
curl -s -H 'Content-Type: application/json' \
  -d '{"principal":"1200.00","annual_rate_percent":"0.00","months":12}' \
  http://127.0.0.1:8080/v1/loan-payment; echo
curl -s -H 'Content-Type: application/json' \
  -d '{"amount":"250.00","available_balance":"500.00"}' \
  http://127.0.0.1:8080/v1/transfer/validate; echo
} | tee evidence/01_local_endpoints.txt
```

Expected output (field order may vary):

```json
{"status": "alive"}
{"status": "ready"}
{"interest": "100.00", "total": "1100.00", "currency": "USD", "method": "simple"}
{"monthly_payment": "100.00", "currency": "USD"}
{"decision": "APPROVED", "posted": false}
```

`/health` only proves the Python process is up. `/ready` actually runs a COBOL calculation. Keep that difference in mind, because it comes back in sections 3-6.

Stop the container with `Ctrl+C` in the first terminal.

---

## **2. Account, region and allowlisted IP**

Find your **public** IPv4 address. A `192.168.x.x` or `10.x.x.x` address from `ipconfig` won't work. **Turn off any VPN first.** With a VPN on, this shows the VPN's exit IP, and the ALB will block you as soon as you disconnect.

```bash
curl -s https://checkip.amazonaws.com
```

Then set the variables that every script reads. Replace `203.0.113.10` (a documentation placeholder) with the address the command above printed:

```bash
export AWS_REGION=us-east-1
export STACK_NAME=seir-lab02-cobol
export ECR_REPO=seir-lab02-cobol
export ALLOWED_CIDR='203.0.113.10/32'
mkdir -p evidence
aws sts get-caller-identity
```

The `mkdir` repeats the one in section 0, so it's safe to run again. `deploy.sh` and the template both refuse `0.0.0.0/0`. Home IPs can change, for example after a router restart. If the endpoint stops answering, check your IP again and update it (see [**Troubleshooting**](#9-troubleshooting)). If you open a new terminal later, run these exports again. The variables only last for the terminal session.

---

## **3. Deploy**

**3.1 Run the deploy script.**

```bash
bash scripts/deploy.sh 2>&1 | tee evidence/03_deploy.txt
```

It does the following, in order:

1. Creates the ECR repository if it doesn't exist yet, with scan on push.
2. Builds the image.
3. Pushes it with a UTC timestamp tag, for example `:20261115143005`.
4. Deploys `infra/lab02.yaml`.

CloudFormation then creates the stack's 28 resources (listed by type in the [**README**](../README.md#cloudformation-resources-28)), including:

- the VPC and subnets;
- the NAT gateway;
- the ALB and target group;
- the KMS key and encrypted log group;
- the IAM execution role;
- the cluster, task definition and two-task service.

Expect this to take 10-15 minutes. The NAT gateway and the ALB take the longest.

The Docker build prints two `FromPlatformFlagConstDisallowed` warnings. They're harmless: the Dockerfile pins `linux/amd64` on purpose, because Fargate runs the tasks on x86_64.

At the end, the script prints the stack outputs:

| **Output**           | Used for                                  |
| -------------------- | ----------------------------------------- |
| **`Endpoint`**       | `http://<alb-dns-name>`, the URL you curl |
| **`ClusterName`**    | ECS cluster name                          |
| **`ServiceName`**    | ECS service name                          |
| **`TargetGroupArn`** | Target group whose health you check       |
| **`LogsName`**       | CloudWatch log group the tasks write to   |

**3.2 Load the outputs into variables.** Later sections use these. Run this block again in every new terminal.

```bash
out() { aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$STACK_NAME" \
          --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
ENDPOINT=$(out Endpoint); CLUSTER=$(out ClusterName); SERVICE=$(out ServiceName)
TG=$(out TargetGroupArn); LOGS=$(out LogsName)
echo "$ENDPOINT | $CLUSTER | $SERVICE | $LOGS"
```

**3.3 Wait until both targets are healthy.** A finished stack doesn't mean the service is ready. The tasks still have to pull the image through the NAT gateway and pass the ALB's `/ready` health check.

```bash
aws ecs wait services-stable --region "$AWS_REGION" --cluster "$CLUSTER" --services "$SERVICE"
aws elbv2 describe-target-health --region "$AWS_REGION" --target-group-arn "$TG" \
  --query 'TargetHealthDescriptions[*].[Target.Id,Target.AvailabilityZone,TargetHealth.State]' --output table
```

Go on only when two IPs show `healthy`, one in each of two AZs. If a target stays `initial` or `unhealthy` for more than about 5 minutes, see [**Troubleshooting**](#9-troubleshooting).

---

## **4. Verify and collect evidence**

**4.1 Run the verify script.**

```bash
bash scripts/verify.sh 2>&1 | tee evidence/04_verify.txt
```

It prints:

1. The service's desired, running and pending counts.
2. The target health.
3. `/ready`, then the interest, loan and transfer responses. They should match section 1.3.
4. Twelve `/v1/info` calls.

Each `/v1/info` response contains `"task": "ip-10-72-..."`, the hostname of the task that answered. Write down whether two different hostnames appear. With only 12 calls, the ALB may happen to send them all to one task, and that's fine.

**4.2 Console screenshots 01-05.** Take each one now, while both tasks are healthy, and save it over its placeholder in `docs/images/`. The CLI command next to each gives the same facts as text, which is useful if your instructor accepts that instead.

| **#**  | File                       | Evidence                 | Console path                                  | CLI alternative          |
| ------ | -------------------------- | ------------------------ | --------------------------------------------- | ------------------------ |
| **01** | `01_service_desired_2.png` | Desired 2 / running 2    | ECS > Clusters > cluster > Services > service | `verify.sh` first table  |
| **02** | `02_targets_healthy.png`   | Two healthy IP targets   | EC2 > Target Groups > target group > Targets  | `verify.sh` second table |
| **03** | `03_tasks_by_az.png`       | Task IDs and AZ / subnet | ECS > Clusters > cluster > Tasks              | command 4.3 below        |
| **04** | `04_cloudwatch_logs.png`   | Adapter request logs     | CloudWatch > Log groups > `$LOGS` > stream    | command 4.4 below        |
| **05** | `05_ecr_image.png`         | Pushed image tag         | ECR > Repositories > `seir-lab02-cobol`       | command 4.5 below        |

For screenshot 04, take section 4.4's command first. It confirms the request lines are there, so the log stream you open isn't just health checks.

![Screenshot 01: ECS service with desired 2 / running 2](images/01_service_desired_2.png)

![Screenshot 02: two healthy IP targets in two AZs](images/02_targets_healthy.png)

![Screenshot 03: both tasks with AZ and private IP](images/03_tasks_by_az.png)

![Screenshot 04: adapter request log lines in CloudWatch](images/04_cloudwatch_logs.png)

![Screenshot 05: pushed image tag in ECR](images/05_ecr_image.png)

**4.3 Tasks and their placement.**

```bash
aws ecs describe-tasks --region "$AWS_REGION" --cluster "$CLUSTER" \
  --tasks $(aws ecs list-tasks --region "$AWS_REGION" --cluster "$CLUSTER" --service-name "$SERVICE" --query 'taskArns' --output text) \
  --query 'tasks[*].[taskArn,lastStatus,availabilityZone,attachments[0].details[?name==`privateIPv4Address`].value|[0]]' \
  --output table | tee evidence/04_tasks.txt
```

**4.4 CloudWatch log records.** The adapter writes one JSON line per request. It never logs request bodies.

```bash
aws logs tail "$LOGS" --region "$AWS_REGION" --since 1h --filter-pattern '?interest ?loan ?transfer ?info' | tee evidence/04_logs.txt
```

You should see one line per `verify.sh` request, for example:

```text
2026-11-15T19:36:12.484000+00:00 ecs/cobol-adapter/1cbc7f75... {"event": "http", "remote": "10.72.2.212", "line": "\"POST /v1/interest HTTP/1.1\" 200 -"}
```

The `remote` address is one of the ALB's private IPs, not yours, and the stream name shows which task answered.

The pattern means "contains any of these words". CloudWatch matches whole words, so a pattern like `"/v1/"` matches nothing. Without `--filter-pattern` you'll mostly see the ALB's `/ready` health checks.

If nothing prints, run `verify.sh` again, or raise `--since`.

**4.5 Image in ECR.**

```bash
aws ecr describe-images --region "$AWS_REGION" --repository-name "$ECR_REPO" \
  --query 'imageDetails[*].[imageTags[0],imagePushedAt,imageSizeInBytes]' --output table | tee evidence/04_ecr.txt
```

Expect one row with your timestamp tag and two untagged (`None`) rows pushed at the same second. That's normal for Docker Desktop. It pushes an image index, which is what the tag points to, together with the image itself and a small build-attestation manifest of about 1 KB.

---

## **5. Failure exercise**

This is the core lesson of the lab. You stop one of the two tasks, then watch the ECS service notice that 1 running task doesn't match its desired count of 2 and start a replacement. Meanwhile, the ALB keeps sending traffic to the healthy task. Only do this in the instructor-approved sandbox.

---

### **5.1 Scripted run (recommended)**

The scripts in `failure/tests/` carry out the seven README steps and save evidence as they go. See [**failure/tests/README.md**](../failure/tests/README.md) for details. To run them all in one go:

```bash
python failure/tests/run_failure_exercise.py
```

It shows which task it is going to stop, asks you to type `STOP`, and then runs these steps:

| **Step** | Script                                                       | What you see                                           |
| -------- | ------------------------------------------------------------ | ------------------------------------------------------ |
| **1**    | `step1_save_healthy_targets.py`                              | Baseline: 2 running, 2 healthy targets                 |
| **2**    | `step2_stop_one_task.py`                                     | `ecs stop-task` on one task (the service is untouched) |
| **3**    | `step3_observe_stop_reason_and_events.py`                    | Stop code `UserInitiated`, reason, service events      |
| **4**    | `step4_observe_replacement_and_registration.py`              | Replacement task starts, new IP registers, healthy     |
| **5**    | `step5_wait_for_steady_state.py`                             | Desired 2 / running 2 / 2 healthy, recovery time       |
| **6**    | `step6_query_ready_and_interest.py`                          | `/ready` and `/v1/interest` still correct              |
| **3b**   | `step3_observe_stop_reason_and_events.py --wait-for-stopped` | Stopped task reaches `STOPPED`, exit code              |
| **7**    | `step7_write_incident_report.py`                             | Draft `failure/evidence/incident_report.md`            |

The whole run takes about 6-8 minutes. Each script ends with a `PASSED` or `FAIL` line, and the runner prints a summary at the end.

**Take screenshots 06-11 while it runs.** Before you start the runner, open the ECS console on the service's **Tasks** and **Events** tabs, and the target group's **Targets** tab. The runner waits only once, at the `STOP` prompt, so use that pause for screenshot 06. After that, it keeps going without stopping:

| **#**  | File                                    | When                                   | What to capture                                                        |
| ------ | --------------------------------------- | -------------------------------------- | ---------------------------------------------------------------------- |
| **06** | `06_failure_baseline.png`               | At the `STOP` prompt, before typing    | Both targets `healthy` (Targets tab)                                   |
| **07** | `07_stopped_task_reason.png` + `_pt2`   | Straight after the stop                | Stopped task `DEACTIVATING`, with its stopped reason                   |
| **08** | `08_replacement_starting.png` + `_pt2`  | About 40 seconds after the stop        | Replacement `PROVISIONING` (Tasks) and the old IP `draining` (Targets) |
| **09** | `09_recovered.png`                      | About 1 minute 10 seconds after        | Desired 2 / running 2, the new IP `healthy`, old IP still `draining`   |
| **10** | `10_service_events.png`                 | After step 5 passes                    | Events: draining, started 1 tasks, registered 1 targets, steady state  |
| **11** | `11_stopped_task_exit_137.png` + `_pt2` | About 7 minutes after (step 3b passes) | Stopped task `STOPPED`, exit code 137 under its container              |

If a moment needs a second view, save it with a `_pt2` suffix, for example `08_replacement_starting_pt2.png`. Slots 07, 08 and 11 below already have one: the task's detail page for 07 and 11, and the Targets tab for 08. The new IP can turn healthy within seconds of appearing, so you may never see it as `initial`.

![Screenshot 06: both targets healthy before the stop](images/06_failure_baseline.png)

![Screenshot 07: stopped task DEACTIVATING in the Tasks list](images/07_stopped_task_reason.png)

![Screenshot 07 part 2: stopped task details, "Task is stopping" with the stopped reason](images/07_stopped_task_reason_pt2.png)

![Screenshot 08: replacement task alongside the DEACTIVATING task](images/08_replacement_starting.png)

![Screenshot 08 part 2: Targets tab with the new IP healthy and the old IP draining](images/08_replacement_starting_pt2.png)

![Screenshot 09: desired 2 / running 2 with the new IP healthy](images/09_recovered.png)

![Screenshot 10: service events during recovery](images/10_service_events.png)

![Screenshot 11: stopped task STOPPED in the Tasks list (Stopped filter)](images/11_stopped_task_exit_137.png)

![Screenshot 11 part 2: stopped task details with container exit code 137](images/11_stopped_task_exit_137_pt2.png)

**If a step fails,** fix the cause and re-run just that script. The earlier results are still in `failure/evidence/state.json`, so the later steps keep working. To start over from scratch, re-run step 1 (it resets the state) once the service is back at 2 healthy targets.

**Run steps 2-4 back to back.** If you run the scripts one at a time, start step 4 within 30 seconds or so of step 2. The replacement's target can turn healthy within seconds of ECS registering it, which is faster than step 4's 10-second polling. Step 4 handles that by using the ECS "registered" event as a lower bound: if it first sees the target healthy within 20 seconds of that event, the time is still pinned.

If step 4 starts minutes late, it can't tell when the target turned healthy. The report then shows an *upper bound* ("healthy by ...") instead of the real recovery time.

---

### **5.2 Manual console path**

Use this path if your instructor wants the task stopped from the console instead. The scripts aren't used here, so you record the evidence yourself.

1. Screenshot the target group's **Targets** tab with both IPs `healthy` (**screenshot 06**).
2. ECS > cluster > service > **Tasks**, select one `RUNNING` task > **Stop** > **Stop selected**. Do **not** delete or update the service.
3. Open the stopped task (turn on the **Stopped** filter if it disappears from the list) and screenshot its **Stopped reason** (**screenshot 07**).
4. Refresh **Tasks** and **Targets** every 10-15 seconds. Screenshot the new task and its new IP (**screenshot 08**). The IP may already be `healthy` the first time you see it.
5. When the service shows desired 2 / running 2 and both targets are healthy, screenshot it (**screenshot 09**), then the service's **Events** tab (**screenshot 10**).
6. About 7 minutes after the stop, screenshot the stopped task as `STOPPED` with exit code 137 (**screenshot 11**).
7. Re-run the endpoint checks:

   ```bash
   curl -s "$ENDPOINT/ready"; echo
   curl -s -H 'Content-Type: application/json' \
     -d '{"principal":"1000.00","annual_rate_percent":"5.00","years":2}' "$ENDPOINT/v1/interest"; echo
   ```

8. Save the service events as text:

   ```bash
   aws ecs describe-services --region "$AWS_REGION" --cluster "$CLUSTER" --services "$SERVICE" \
     --query 'services[0].events[:15].[createdAt,message]' --output table | tee evidence/05_service_events.txt
   ```

---

### **5.3 What to expect**

These timings come from the 2026-11-15 run of this lab. They are taken from the ECS events, the scripts' output and the tasks' CloudWatch logs. Yours will differ by a few seconds to tens of seconds.

| **Since stop** | What happens                                                                              |
| -------------- | ----------------------------------------------------------------------------------------- |
| **0 s**        | `stop-task` accepted; task goes to `DEACTIVATING`, its target is still `healthy`          |
| **36 s**       | ECS event: `deregistered 1 targets`; the old IP starts `draining` and gets no new traffic |
| **37 s**       | ECS event: `has started 1 tasks`; the replacement is `PROVISIONING`                       |
| **1m 03s**     | Replacement is `ACTIVATING` (ECS is registering it with the target group)                 |
| **1m 04s**     | ECS event: `registered 1 targets`; both ALB nodes' first `/ready` checks pass at once     |
| **1m 06s**     | New target is `healthy`, about 2 s after registration                                     |
| **1m 08s**     | Replacement `RUNNING`: desired 2 / running 2 / two healthy targets (recovered)            |
| **~5m 45s**    | Draining ends, 300 s after deregistration; task goes to `STOPPING`                        |
| **~6m 50s**    | Task is `DEPROVISIONING` (network interface removed)                                      |
| **7m 00s**     | Task is `STOPPED`, container exit code 137                                                |

Throughout, the surviving task stays `healthy` and `/ready` keeps answering through the ALB. The service runs at half capacity, but it never goes down.

The new target turned healthy about 2 seconds after it registered. That's much sooner than two health checks 30 seconds apart would take, even though the target group's healthy threshold is 2. Its CloudWatch logs show why: the first `/ready` check from each of the two ALB nodes arrived the second it registered, both passed, and AWS reported it healthy right away. The next round of checks didn't come until 30 seconds later. So in practice, almost all of the recovery time is ECS starting the replacement and Fargate provisioning it.

Also note the first 36 seconds. The stopped task is still `DEACTIVATING` but registered and healthy, so the ALB keeps sending it requests, and it can still answer them. Only after ECS deregisters it does draining start.

The stopped task's container usually exits with code **137**. The adapter runs as PID 1 and has no SIGTERM handler, so ECS waits out the 30-second stop timeout and then kills it with SIGKILL. That's expected, not a fault in the replacement.

---

### **5.4 Incident report**

`step7_write_incident_report.py` writes a draft to `failure/evidence/incident_report.md`. It includes a 9-sentence summary, a timeline, the ECS events and the stopped-task details. The assignment asks for **5-10 sentences in your own words**, so use the draft as notes and write the report yourself. Save your paragraph to a file, for example `my_summary.txt`. Then run `python failure/tests/step7_write_incident_report.py --summary-file my_summary.txt`, which rebuilds `incident_report.md` with your summary and the aligned timeline, events and evidence tables. It should cover:

- **What happened:** which task you stopped, when, and how (`stop-task` or the console, with stop code `UserInitiated`).
- **Desired-state reconciliation:** the service stores a count (2), not specific tasks. It saw 1 running, started a replacement, and the replacement got a new IP.
- **ALB health:** the old target drained. The new target got no traffic until it passed `/ready`, while the surviving task carried all requests.
- **Recovery:** how long it took to get back to desired 2 / running 2 with 2 healthy targets, and what took most of that time. Usually that's ECS starting the replacement, Fargate provisioning it and the image pull through the NAT gateway. The health check took only seconds.
- **Verification:** `/ready` and `/v1/interest` returned correct results afterwards.

If the report says "upper bound" anywhere, say so in your version too, rather than presenting that time as exact.

---

## **6. Extra failure (instructor only)**

The instructor may deploy a deliberately broken image, from a separate branch, in which the COBOL binary can't run. With that image:

- `/health` still returns 200;
- `/ready` returns 503 `{"status": "unready"}`;
- the ALB marks the target `unhealthy` and stops sending it traffic.

You restore the known-good image by running `bash scripts/deploy.sh` from this branch. That builds and pushes a fresh image and rolls out a new task definition. The failure scripts don't automate this exercise. Don't modify IAM roles or shared infrastructure to create a failure yourself.

---

## **7. Cleanup and confirm**

Make sure all your evidence is saved first: screenshots 01-11 in `docs/images/`, `evidence/`, `failure/evidence/`. Once the stack is gone, so are the stopped-task records and logs.

```bash
bash scripts/cleanup.sh 2>&1 | tee evidence/07_cleanup.txt
```

Type `DELETE` at the prompt. The script deletes the stack, waits for the deletion to finish (5-15 minutes), and then force-deletes the ECR repository and its images.

Deleting the stack also schedules the `LogsKey` KMS key for deletion, with a 7-day waiting period. That's normal, and nothing further is needed.

**Screenshot 12.** In CloudFormation > Stacks, set the filter to **Deleted**, and screenshot `seir-lab02-cobol` with status `DELETE_COMPLETE`.

![Screenshot 12: stack seir-lab02-cobol DELETE_COMPLETE](images/12_cleanup_stack_deleted.png)

Confirm that nothing billable is left. Run these in the same region:

```bash
{
aws cloudformation describe-stacks --region "$AWS_REGION" --stack-name "$STACK_NAME" 2>&1 | tail -1
aws ecr describe-repositories --region "$AWS_REGION" --repository-names "$ECR_REPO" 2>&1 | tail -1
aws ec2 describe-nat-gateways --region "$AWS_REGION" --filter Name=state,Values=pending,available \
  --query 'NatGateways[*].NatGatewayId' --output text
aws ec2 describe-addresses --region "$AWS_REGION" --query 'Addresses[*].PublicIp' --output text
aws elbv2 describe-load-balancers --region "$AWS_REGION" --query 'LoadBalancers[*].LoadBalancerName' --output text
} | tee -a evidence/07_cleanup.txt
```

| **Check**          | Expect after cleanup                              |
| ------------------ | ------------------------------------------------- |
| **Stack**          | `Stack with id seir-lab02-cobol does not exist`   |
| **ECR repository** | `RepositoryNotFoundException`                     |
| **NAT gateways**   | Empty, unless other stacks in the account own one |
| **Elastic IPs**    | Empty, unless other stacks in the account own one |
| **Load balancers** | Empty, unless other stacks in the account own one |

The last three checks cover the whole account in that region. If anything is listed, make sure it belongs to another stack before you worry about it.

If the deletion fails, the script stops before it deletes the ECR repository. See [**Troubleshooting**](#9-troubleshooting), then run `cleanup.sh` again.

---

## **8. Submission checklist**

| **README checklist item**                          | Evidence                                                             |
| -------------------------------------------------- | -------------------------------------------------------------------- |
| **Local Docker and COBOL app responds**            | `evidence/01_unit_tests.txt`, `evidence/01_local_endpoints.txt`      |
| **Image present in Amazon ECR**                    | Screenshot 05, `evidence/04_ecr.txt`                                 |
| **ECS desired and running count show 2**           | Screenshot 01, `evidence/04_verify.txt`                              |
| **Two healthy target-group IPs across AZs**        | Screenshots 02-03, `evidence/04_verify.txt`, `evidence/04_tasks.txt` |
| **Interest, loan and transfer responses**          | `evidence/04_verify.txt`                                             |
| **Stopped task and its replacement (screenshots)** | Screenshots 06-11, `failure/evidence/step3_*`, `step4_*`             |
| **CloudWatch log evidence**                        | Screenshot 04, `evidence/04_logs.txt`                                |
| **5-10 sentence incident report**                  | Your rewrite of `failure/evidence/incident_report.md`                |
| **Cleanup confirmation**                           | Screenshot 12, `evidence/07_cleanup.txt`                             |

---

## **9. Troubleshooting**

The README has a [**troubleshooting table**](../README.md#troubleshooting) for the common AWS problems. These are the extra cases you're likely to run into with this runbook:

| **Symptom**                                                     | Fix                                                                                                |
| --------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| **`$'\r': command not found` from a script**                    | The script has Windows line endings. Run `sed -i 's/\r$//' scripts/*.sh`                           |
| **`tee: evidence/...: No such file or directory`**              | Run `mkdir -p evidence`, then re-run the command (the output wasn't saved)                         |
| **`Bind for 127.0.0.1:8080 failed: port is already allocated`** | Another container holds port 8080. `docker ps`, then `docker stop <name>`, and re-run `docker run` |
| **`python3: command not found` or Microsoft Store**             | Use `python` on Windows                                                                            |
| **`aws logs tail` with a filter prints nothing**                | Use the word pattern in section 4.4; CloudWatch matches whole words only                           |
| **`docker` errors on build or login**                           | Start Docker Desktop and wait until it says the engine is running                                  |
| **`ALLOWED_CIDR` error or `AllowedPattern` failure**            | Set `ALLOWED_CIDR` to `<public ip>/32` (section 2)                                                 |
| **Stack fails on `LogsKey` with `AccessDenied`**                | Your sandbox blocks `kms:CreateKey`. Ask the instructor for a role that allows it                  |
| **Stack is `ROLLBACK_COMPLETE`**                                | Read the first failure (below), delete the stack, fix the cause, deploy again                      |
| **curl to `$ENDPOINT` hangs or times out**                      | Your public IP changed. Update `AllowedCidr` (below)                                               |
| **Targets stay `unhealthy`**                                    | `aws logs tail "$LOGS" --since 15m` and look for COBOL or port errors                              |
| **Failure step 2 refuses to stop a task**                       | The baseline isn't healthy yet. Wait, then run step 1 again                                        |
| **Failure report shows "upper bound" times**                    | Step 4 started late. Re-run step 7, then next time run steps 2-4 back to back                      |
| **`cleanup.sh` fails at `stack-delete-complete`**               | Read the first failure (below), wait a few minutes, run `cleanup.sh` again                         |

**Find the first CloudFormation failure:**

```bash
aws cloudformation describe-stack-events --region "$AWS_REGION" --stack-name "$STACK_NAME" \
  --query 'StackEvents[?contains(ResourceStatus, `FAILED`)].[Timestamp,LogicalResourceId,ResourceStatusReason]' \
  --output table
```

The bottom row is the earliest failure, and usually the real cause. Rows above it are often just CloudFormation cancelling other resources.

**Update the allowlisted IP without rebuilding the image:**

```bash
export ALLOWED_CIDR="$(curl -s https://checkip.amazonaws.com)/32"
aws cloudformation update-stack --region "$AWS_REGION" --stack-name "$STACK_NAME" \
  --use-previous-template --capabilities CAPABILITY_IAM \
  --parameters ParameterKey=ImageUri,UsePreviousValue=true ParameterKey=AllowedCidr,ParameterValue="$ALLOWED_CIDR"
aws cloudformation wait stack-update-complete --region "$AWS_REGION" --stack-name "$STACK_NAME"
```

Running `bash scripts/deploy.sh` again also updates the IP, but it builds and pushes a new image and rolls out a new task definition at the same time.

---

## **10. Discussion notes**

These are starting points for the README's architectural discussion questions, drawn from how this lab is built:

- **Service vs `run-task`:** `run-task` starts tasks once, and nothing watches them afterwards. A service stores a desired count, and the ECS scheduler keeps adjusting the actual tasks to match it. Section 5 shows that reconciliation happening.
- **Target type `ip`:** with `awsvpc` networking, every Fargate task gets its own network interface and private IP, and there is no EC2 instance to register. So the target group has to register IPs, which change every time a task is replaced.
- **NAT for private tasks:** the tasks have no public IP. To pull from ECR and send logs to CloudWatch, they reach AWS through the NAT gateway. VPC endpoints for ECR, S3 and Logs would remove the NAT gateway, at the cost of more setup.
- **`/ready` vs `/health`:** `/ready` runs `INTEREST|100.00|0.00|1` through the COBOL binary and checks the result. A broken binary, a missing `libcob` or a timeout therefore takes the target out of service. `/health` would keep returning 200 in those cases.
- **Before real financial data:**
  - HTTPS with ACM, authentication and authorization, and WAF;
  - a persistent, audited ledger with idempotent transfers;
  - secrets management;
  - private access or tighter network controls;
  - log retention and monitoring requirements;
  - separate accounts for each environment.
