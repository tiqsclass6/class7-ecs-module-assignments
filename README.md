# **SEIR Module 3 / Lab 01: Run COBOL on Amazon ECS Fargate**

> Package a COBOL batch program in a Docker image, push it to Amazon ECR, and run it once as an ECS Fargate task. Verify the exit code and the CloudWatch output, then break it on purpose in four ways.

**![SEIR Module 3](https://img.shields.io/badge/SEIR-Module%203%20%7C%20Lab%2001-1F6FEB?style=for-the-badge)**
**![AWS](https://img.shields.io/badge/AWS-ECS%20Fargate-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)**
**![Docker](https://img.shields.io/badge/Docker-linux%2Famd64-2496ED?style=for-the-badge&logo=docker&logoColor=white)**
**![Terraform](https://img.shields.io/badge/Terraform-%3E%3D%201.5-7B42BC?style=for-the-badge&logo=terraform&logoColor=white)**
**![GnuCOBOL](https://img.shields.io/badge/GnuCOBOL-batch-1F4E79?style=for-the-badge)**
**![Bash](https://img.shields.io/badge/Bash-Git%20Bash%20%2F%20MSYS2-4EAA25?style=for-the-badge&logo=gnubash&logoColor=white)**
**![Failure exercises](https://img.shields.io/badge/failure%20exercises-4%2F4%20passed-2EA043?style=for-the-badge)**

---

## **Lab Overview**

**What the lab does.** `cobol/hello.cbl` is a GnuCOBOL program that computes a fixed-value debit and checks a financial invariant. The program exits with code 0 when the invariant holds and 12 when it fails. A multi-stage Dockerfile compiles it, and the image is pushed to ECR (`seir-cobol-finance:lab1`). An ECS task runs the image on Fargate, and stdout goes to CloudWatch Logs (`/ecs/seir-cobol-batch`).

**Why it matters.** On EC2 you manage the OS that runs the COBOL. On Fargate you ship a container image and AWS runs it. The batch job exits when it finishes, so it runs as a one-shot task, not as an ECS service.

**Status.**

| **Part**                                | Status                                                          |
| --------------------------------------- | --------------------------------------------------------------- |
| **Local build and run**                 | Done                                                            |
| **Deploy to ECS (`scripts/deploy.sh`)** | Done, task exit code 0                                          |
| **Console verification**                | Done                                                            |
| **Failure exercises 1-4**               | Done                                                            |
| **Teardown**                            | Done (cluster, ECR repository, log group, local images removed) |

---

## **Requirements**

| **Tool**                             | Needed?  | Notes                                                                                                                          |
| ------------------------------------ | -------- | ------------------------------------------------------------------------------------------------------------------------------ |
| **Docker Desktop**                   | Yes      | Linux containers. The engine must be running before `scripts/deploy.sh`.                                                       |
| **AWS CLI v2**                       | Yes      | Logged in, checked with `aws sts get-caller-identity`. Tested with 2.42.7.                                                     |
| **Bash**                             | Yes      | Git Bash or MSYS2 on Windows (tested in UCRT64). WSL2 or Linux also works.                                                     |
| **AWS Console**                      | Yes      | Used to verify ECR, ECS, CloudWatch and the EC2 security group.                                                                |
| **Default VPC**                      | Yes      | In the target Region, with a subnet that has internet routing.                                                                 |
| **Terraform**                        | Optional | `terraform/` provisions the same resources. Use it or `scripts/deploy.sh`, not both. Terraform 1.5 or later, AWS provider 6.x. |
| **Python**                           | No       | Not used by this lab.                                                                                                          |
| **Git**                              | Optional | For version control. The folder is not yet a git repository.                                                                   |
| **Jenkins, GCP Console, gcloud CLI** | No       | Not used by this lab.                                                                                                          |

---

## **Project Structure**

```text
seir_cobol_ecs_lab/
├── cobol/
│   └── hello.cbl               # sample financial batch program (synthetic figures)
├── docs/
│   ├── runbook.md              # the lab walkthrough
│   ├── install.md              # identical copy of runbook.md
│   └── images/                 # evidence: terminal captures and console screenshots
├── scripts/
│   ├── deploy.sh               # provisions, builds, pushes, runs, and reports
│   └── tests/                  # Lab 01 failure exercises (runbook section 5)
│       ├── common.sh           # shared helpers
│       ├── 01-compile-failure.sh
│       ├── 02-invariant-failure.sh [--aws]
│       ├── 03-bad-image-tag.sh
│       ├── 04-iam-failure.sh
│       └── run-all.sh [--local]
├── terraform/                  # optional Terraform path for the same resources
│   ├── .terraform/             # generated by terraform init (git-ignored)
│   ├── .terraform.lock.hcl     # provider lock file (committed)
│   ├── main.tf                 # resources: security group, IAM role, ECR, ECS, logs
│   ├── outputs.tf              # build, push, and run-task commands
│   ├── README.md               # Terraform path walkthrough
│   ├── task-definition.json    # leftover from an earlier deploy.sh (git-ignored)
│   ├── variables.tf            # aws_region, image_tag, log_retention_days
│   └── versions.tf             # Terraform and provider versions; S3 backend
├── .gitignore
├── Dockerfile                  # multi-stage GnuCOBOL build; non-root runtime
└── README.md
```

---

## **Steps Used to Complete This Lab**

The full steps are in [**docs/runbook.md**](docs/runbook.md). These are the steps I ran, including the fixes I needed on Windows.

1. **Check the tools.** Confirm the AWS CLI, Docker, your identity, and the default VPC. Evidence: `docs/images/01-prerequisites.txt`.
2. **Build and run locally.** `docker build --platform linux/amd64 -t seir-cobol-finance:lab1 .`, then `docker run --rm --platform linux/amd64 seir-cobol-finance:lab1`. Expect exit 0 and `FINANCIAL INVARIANT PASSED`. Evidence: `02-local-build-and-run`.
3. **Deploy.** `AWS_REGION=us-east-1 ./scripts/deploy.sh`. The script builds the image, runs it locally, provisions the AWS resources, pushes the image, runs the task, and prints the exit code and CloudWatch lines. Evidence: `03-deploy-output`.
4. **Verify in the console.** Check ECR, the ECS task, CloudWatch, and the security group (no inbound rules). Evidence: `04-verify-cli.txt` and `04a`-`04e`.
5. **Run the failure exercises.** `scripts/tests/run-all.sh --local` runs the Docker-only exercises. `scripts/tests/run-all.sh` runs all four. Results are in the next section.

The most time-consuming part was getting the deploy script to run under Git Bash. See Lessons Learned.

---

## **Artifacts and Screenshots**

Evidence is in [**`docs/images/`**](docs/images/). Terminal output is saved as a `.txt` file with a matching rendered `.png`. Console captures are `.jpg` files.

Account IDs, VPC and security group IDs, task and request IDs, IP addresses, and IAM identifiers are redacted. Redacted values appear as placeholders such as `123456789012` and `sg-0example000000000`.

| **Runbook step**       | Evidence                                       | What it shows                                        |
| ---------------------- | ---------------------------------------------- | ---------------------------------------------------- |
| **1. Tools**           | `01-prerequisites.txt` / `.png`                | AWS CLI and Docker versions, identity, default VPC   |
| **2. Local test**      | `02-local-build-and-run.txt` / `.png`          | Exit 0, `FINANCIAL INVARIANT PASSED`                 |
| **3. Deploy**          | `03-deploy-output.txt` / `.png`                | Task exit code 0, CloudWatch lines                   |
| **4. Verify (CLI)**    | `04-verify-cli.txt` / `.png`                   | Exit code, ECR tags, security group rules, log lines |
| **4a. ECR**            | `04a-ecr-image-lab1.jpg`                       | `seir-cobol-finance` with the `lab1` image           |
| **4b. ECS cluster**    | `04b-ecs-cluster-stopped-task.jpg`             | Cluster `seir-module3` with the stopped task         |
| **4c. ECS task**       | `04c-ecs-task-configuration.jpg`               | Stopped task on `seir-cobol-batch:11`                |
| **4d. CloudWatch**     | `04d-cloudwatch-log-group.jpg`                 | `/ecs/seir-cobol-batch`, 1-week retention            |
| **4e. Security group** | `04e-security-group-no-ingress.jpg`            | `seir-cobol-no-ingress`, 0 inbound rules             |
| **5. Exercise 3**      | `05-test-03-bad-image-tag.txt`                 | Pull failure, no container exit code                 |
| **5. Exercise 4**      | `06-test-04-iam-failure.txt` / `-terminal.png` | Access denied on ECR, container never started        |

### **Lab Step Screenshots**

#### **1. Prerequisites**

**![Prerequisites: AWS CLI, Docker, identity, default VPC](docs/images/01-prerequisites.png)**

#### **2. Local build and run**

**![Local build and run: FINANCIAL INVARIANT PASSED](docs/images/02-local-build-and-run.png)**

#### **3. Deploy to ECS**

**![scripts/deploy.sh run with task exit code 0](docs/images/03-deploy-output.png)**

#### **4. Verification (CLI)**

**![CLI verification: exit code, ECR tags, security group rules, log lines](docs/images/04-verify-cli.png)**

##### **4a. ECR repository**

**![ECR repository seir-cobol-finance with the lab1 image](docs/images/04a-ecr-image-lab1.jpg)**

##### **4b. ECS cluster**

**![Cluster seir-module3 with the stopped task](docs/images/04b-ecs-cluster-stopped-task.jpg)**

##### **4c. ECS task configuration**

**![Stopped task on seir-cobol-batch:11](docs/images/04c-ecs-task-configuration.jpg)**

##### **4d. CloudWatch log group**

**![Log group /ecs/seir-cobol-batch with 1-week retention](docs/images/04d-cloudwatch-log-group.jpg)**

##### **4e. Security group**

**![seir-cobol-no-ingress with 0 inbound rules](docs/images/04e-security-group-no-ingress.jpg)**

#### **5. Failure exercise 4 (IAM failure)**

**![Exercise 4 terminal output: access denied, container never started](docs/images/06-test-04-iam-failure-terminal.png)**

### **Failure exercise results (runbook section 5)**

| **Exercise**             | Script                                        | Evidence                                                                            | Status        |
| ------------------------ | --------------------------------------------- | ----------------------------------------------------------------------------------- | ------------- |
| **1. Compile failure**   | `scripts/tests/01-compile-failure.sh`         | `07-failure-exercises-local.txt`; passed locally                                    | Passed        |
| **2. Invariant failure** | `scripts/tests/02-invariant-failure.sh --aws` | `07-failure-exercises-local.txt` (local) and `08-test-02-invariant-failure-aws.txt` | Passed on AWS |
| **3. Bad image tag**     | `scripts/tests/03-bad-image-tag.sh`           | `05-test-03-bad-image-tag.txt`                                                      | Passed on AWS |
| **4. IAM failure**       | `scripts/tests/04-iam-failure.sh`             | `06-test-04-iam-failure.txt` and `06-test-04-iam-failure-terminal.png`              | Passed on AWS |

Exercises 1 and 2 are saved in `docs/images/07-failure-exercises-local.txt`.

---

## **Teardown**

Done. The cluster, ECR repository, log group, and local lab images were removed. The security group and the IAM role `seir-ecs-task-execution-lab` were deleted afterwards, so **no Lab 01 resources remain in AWS**. Evidence, including the final check: `docs/images/09-teardown.txt`.

The runbook's cleanup (section 7) deletes the cluster, ECR repository, and log group:

```bash
export AWS_REGION=us-east-1
MSYS_NO_PATHCONV=1 aws ecs delete-cluster --cluster seir-module3 --region "$AWS_REGION"
aws ecr delete-repository --repository-name seir-cobol-finance --force --region "$AWS_REGION"
MSYS_NO_PATHCONV=1 aws logs delete-log-group --log-group-name /ecs/seir-cobol-batch --region "$AWS_REGION"
```

These commands leave the IAM role `seir-ecs-task-execution-lab` and the security group `seir-cobol-no-ingress` in place. Delete them only after confirming nothing else uses them; `scripts/deploy.sh` recreates both if you run the lab again. For the role, detach the policy first:

```bash
MSYS_NO_PATHCONV=1 aws iam detach-role-policy --role-name seir-ecs-task-execution-lab --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
aws iam delete-role --role-name seir-ecs-task-execution-lab
``` If you provisioned with Terraform, `terraform destroy` removes everything.

---

## **Lessons Learned**

**a. Relevance to the customer.** Legacy batch programs can run in containers without a rewrite. The same image runs in any account that can pull it, and the exit code and logs can feed monitoring. A failed invariant has to fail the job, so the exit code is part of the contract.

**b. Struggles.**

- **Git Bash rewrites paths.** Arguments that start with `/`, such as `/ecs/seir-cobol-batch`, are converted to Windows paths before `aws.exe` sees them. `create-log-group` failed and the error was hidden, so the task later failed with `ResourceNotFoundException`. The fix is `MSYS_NO_PATHCONV=1`, which the script sets.
- **Temp files on Windows.** `file:///tmp/...` does not resolve for the native AWS CLI. The script now passes the JSON inline.
- **Docker Desktop.** `deploy.sh` stopped at the build step with "failed to connect to the docker API" because the engine wasn't running. The script now checks `docker info` first.
- **Silent failures.** The first script swallowed errors with `|| true`. The current one fails on unexpected errors and reports them.
- **IAM propagation.** A new role isn't usable right away, so the script waits 15 seconds after creating it.

**c. Teardown and savings.** Teardown is done. The savings are small but real, because this lab is a one-shot batch job rather than an always-on service. Each task run (0.25 vCPU, 0.5 GB, about 10 seconds, billed for the 1-minute Fargate minimum) costs a fraction of a cent. What keeps charging after the lab are the leftovers: about 45 MB of ECR image storage and the CloudWatch log group, a few cents a month together at standard us-east-1 list prices. Deleting the repository, cluster and log group brings that to zero. The cleanup itself had no problems, because the commands already carried the `MSYS_NO_PATHCONV=1` prefix that the deploy needed. The real lesson for later labs: always-on resources such as a NAT gateway, a load balancer or an RDS instance cost roughly $0.15 an hour together, so teardown matters far more there.

---

## **References**

### **AWS, Terraform, and GnuCOBOL documentation**

- [**Amazon ECS: Creating a container image**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/create-container-image.html)
- [**Amazon ECR: Getting started with the AWS CLI**](https://docs.aws.amazon.com/AmazonECR/latest/userguide/getting-started-cli.html)
- [**Amazon ECS: Task execution IAM role**](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_execution_IAM_role.html)
- [**GnuCOBOL: `cobc` compiler reference**](https://manpages.debian.org/unstable/gnucobol/cobc.1.en.html)
- [**Terraform: AWS provider documentation**](https://registry.terraform.io/providers/hashicorp/aws/latest/docs)

---

## **Troubleshooting**

### **a. Programs that failed during the lab**

- `aws`: `ParamValidation ... /tmp/seir-ecs-trust.json`. Fixed by passing the JSON inline.
- `aws`: `InvalidParameterException ... logGroupName`. Fixed with `MSYS_NO_PATHCONV=1`.
- `docker`: `failed to connect to the docker API at npipe`. Fix: start Docker Desktop.
- `ECS`: `ResourceInitializationError ... The specified log group does not exist`. The log group was not created. See Lessons Learned.

### **b. Commands to check the setup**

- Versions: `aws --version`, `docker --version`
- Docker engine: `docker info`
- Identity and default VPC: `aws sts get-caller-identity`, `aws ec2 describe-vpcs --filters Name=isDefault,Values=true`
- A stopped task: `aws ecs describe-tasks --cluster seir-module3 --tasks <arn> --query 'tasks[0].[stopCode,stoppedReason,containers[0].exitCode]'`
- The log group and its retention: `aws logs describe-log-groups --log-group-name-prefix /ecs/seir-cobol-batch`

---

## **Author**

| **Role**           | **Name**                                 |
| ------------------ | ---------------------------------------- |
| **Author**         | T.I.Q.S.                                 |
| **Group Leader**   | John Sweeney                             |
| **Group Name**     | JerMutants - Brotherhood of the Wolfpack |
| **Cloud Platform** | AWS                                      |
| **Lab**            | Lab 1                                    |
| **Project**        | COBOL on ECS Fargate                     |
| **Version**        | 1.0                                      |
| **Last Updated**   | November 30, 2026                        |
