# **SEIR Foundations — Module 3 / Lab 02 / Gate 01: Local COBOL + FastAPI Service in Docker**

> Turn Lab 01's one-shot COBOL batch run into a persistent HTTP service. FastAPI validates each request, and GnuCOBOL does the financial math. The gate proves the compiled binary is really doing the work, and shows why a load balancer must check `/ready` instead of `/health`.

**![SEIR Module 3](https://img.shields.io/badge/SEIR-Module%203%20%7C%20Lab%2002%20Gate%2001-1F6FEB?style=for-the-badge)**
**![GnuCOBOL](https://img.shields.io/badge/GnuCOBOL-compiled%20in%20Docker-005CA5?style=for-the-badge)**
**![FastAPI](https://img.shields.io/badge/FastAPI-0.128.2-009688?style=for-the-badge&logo=fastapi&logoColor=white)**
**![Docker](https://img.shields.io/badge/Docker-linux%2Famd64-2496ED?style=for-the-badge&logo=docker&logoColor=white)**
**![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)**
**![Cost](https://img.shields.io/badge/AWS%20cost-%240%20local%20only-2EA043?style=for-the-badge)**

---

## **Lab Overview**

**What the lab does.** A FastAPI service on port 8080 accepts interest, loan-payment, and transfer-eligibility requests. Each request runs the compiled GnuCOBOL program `finance` with validated arguments, and the result comes back as JSON.

```text
curl -> FastAPI :8080 -> subprocess.run(GnuCOBOL executable) -> result -> JSON
```

- **Validation.** FastAPI and Pydantic validate input and build the JSON response.
- **Calculation.** Simple interest, amortized loan payment, and transfer eligibility are computed in GnuCOBOL.
- **Process model.** Each request launches the COBOL binary. That demonstrates a language boundary. It is not a high-throughput production design.
- **Health signals.** `/health` checks only the HTTP process. `/ready` runs a COBOL `PING` and returns 503 when COBOL is unavailable.
- **Logging.** Application logs are structured JSON lines, ready for CloudWatch in Gate 02.

**Why it matters.** A web process can be alive and still unable to do its job. This gate proves that with a deliberately broken binary, and the lesson decides how the Gate 02 load balancer checks health.

**Synthetic data only.** No real banking, deposits, customer records, ledger updates, or production financial use. This is an instructional sample, not a certified financial engine.

**Course source.** [**SEIR-Foundations `module3/lesson2_cobol/gate01`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/lesson2_cobol/gate01).

**Status.** Complete. Every command was run and captured on 2026-12-06 on Windows 11 with Docker Desktop 29.10.1, Git Bash, curl 8.22, and Python 3.14.10. All six deliverables are recorded below. No AWS resources were created.

**Course notes.**

- Confirm COBOL results directly. Mocked unit tests alone do not prove binary behavior.
- Before Gate 02, evaluate overflow and rounding edge cases and add integration tests against the built image.

---

## **Requirements**

| **Tool**                | Used for                                                                                   |
| ----------------------- | ------------------------------------------------------------------------------------------ |
| **Docker Desktop**      | Linux containers on `linux/amd64`. Builds the image and compiles the COBOL. Engine 29.10.1 |
| **Git and Git Bash**    | Every command in this gate. Git Bash needs `MSYS_NO_PATHCONV=1` for container paths        |
| **curl**                | Endpoint checks and `scripts/smoke.sh`. Tested with 8.22                                   |
| **Python 3.11 to 3.14** | Optional mocked unit tests only. This run used 3.14.10 through a `~/bin/python3` wrapper   |

No AWS account, AWS CLI, or Terraform is needed for Gate 01.

---

## **Project Structure**

```text
seir_lab02_gate01/
├── app/
│   └── main.py                FastAPI service that calls the COBOL binary
├── cobol/
│   └── finance.cbl            GnuCOBOL source: PING, INTEREST, LOAN, TRANSFER
├── deliverables/
│   └── DELIVERABLE5.md        Why the ALB must use /ready
├── docs/
│   ├── RUNBOOK.md             Start-to-finish checklist with expected output
│   ├── build-full-log.txt     Untrimmed docker build output
│   └── images/                Deliverable screenshots
├── scripts/
│   └── smoke.sh               Calls all six endpoints
├── tests/
│   └── test_api.py            Mocked HTTP contract tests
├── Dockerfile                 Builder stage compiles COBOL; runtime stage runs FastAPI
├── README.md                  This file
├── requirements.txt           Runtime dependencies
└── requirements-dev.txt       Test dependencies
```

---

## **Steps Used to Complete This Lab**

The full checklist with every expected output is in [`docs/RUNBOOK.md`](docs/RUNBOOK.md). Run every command in Git Bash from the Gate 01 root.

1. **Check prerequisites.** `docker version` must show `linux/amd64` on the Server line, and port 8080 must be free.

   ```bash
   docker version --format '{{.Client.Version}} / {{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}'
   cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab02_gate01
   ```

2. **Run the mocked unit tests (optional).** They test the HTTP contract with the COBOL runner mocked. Result: `9 passed, 1 warning`. The warning is a Starlette `DeprecationWarning` and is expected.

   ```bash
   python3 -m venv .venv
   .venv/Scripts/python -m pip install -q -r requirements-dev.txt
   .venv/Scripts/python -m pytest tests/ -v
   ```

3. **Build the image and compile the real COBOL.** `--no-cache` forces the `cobc` step to run, and `--progress=plain` prints it. Docker Desktop uses BuildKit, so look for `naming to docker.io/library/seir-cobol-lab02:gate01 done` instead of `Successfully built`.

   ```bash
   docker build --no-cache --progress=plain --platform linux/amd64 -t seir-cobol-lab02:gate01 .
   docker images seir-cobol-lab02:gate01
   ```

4. **Run the service.** The capture used detached mode. Startup prints `Uvicorn running on http://0.0.0.0:8080`.

   ```bash
   docker run -d --rm --platform linux/amd64 --name seir-lab02 \
     -p 127.0.0.1:8080:8080 seir-cobol-lab02:gate01
   docker logs seir-lab02
   ```

5. **Smoke-test all six endpoints.** Result: interest `100.00`, total `1100.00`, monthly payment `100.00`, and transfer decision `APPROVED` with `"posted":false`.

   ```bash
   bash scripts/smoke.sh
   ```

6. **Prove COBOL is doing the work.** Run the binary directly, bypassing Python. Keep the `MSYS_NO_PATHCONV=1` prefix. Result: `OK|READY`, `OK|100.00|1100.00`, `OK|100.00`, `OK|APPROVED`, matching the API.

   ```bash
   MSYS_NO_PATHCONV=1 docker exec seir-lab02 /usr/local/bin/finance PING 0 0 0
   MSYS_NO_PATHCONV=1 docker exec seir-lab02 /usr/local/bin/finance INTEREST 1000.00 5.00 2
   MSYS_NO_PATHCONV=1 docker exec seir-lab02 /usr/local/bin/finance LOAN 1200.00 0.00 12
   MSYS_NO_PATHCONV=1 docker exec seir-lab02 /usr/local/bin/finance TRANSFER 250.00 500.00 0
   ```

7. **Break the binary on purpose.** Stop the good container first, because it still owns port 8080. Then start one with an invalid `COBOL_BIN`. Result: `health=200`, `ready=503`, and `{"detail":"COBOL backend unavailable"}`. The container log records `cobol_execution_failure` with `FileNotFoundError`.

   ```bash
   docker stop seir-lab02
   MSYS_NO_PATHCONV=1 docker run -d --rm --platform linux/amd64 --name seir-lab02-broken \
     -e COBOL_BIN=/not/a/real/finance \
     -p 127.0.0.1:8080:8080 seir-cobol-lab02:gate01
   curl -s -o /dev/null -w "health=%{http_code}\n" http://127.0.0.1:8080/health
   curl -s -o /dev/null -w "ready=%{http_code}\n"  http://127.0.0.1:8080/ready
   curl -s http://127.0.0.1:8080/ready; echo
   ```

8. **Write deliverable 6.** [`deliverables/DELIVERABLE5.md`](deliverables/DELIVERABLE5.md) explains why the Gate 02 ALB must health-check `/ready`.

---

## **Artifacts**

| **Deliverable**                     | File                                                                                           |
| ----------------------------------- | ---------------------------------------------------------------------------------------------- |
| **1. `docker build` with GnuCOBOL** | [`docs/images/deliverable1-docker-build.png`](docs/images/deliverable1-docker-build.png)       |
| **2–3. `/health`, `/ready`, JSON**  | [`docs/images/deliverable2-smoke-test.png`](docs/images/deliverable2-smoke-test.png)           |
| **4. `docker exec ... finance`**    | [`docs/images/deliverable3-cobol-direct.png`](docs/images/deliverable3-cobol-direct.png)       |
| **5. Broken binary 200 vs 503**     | [`docs/images/deliverable4-health-vs-ready.png`](docs/images/deliverable4-health-vs-ready.png) |
| **6. `/ready` vs `/health`**        | [`deliverables/DELIVERABLE5.md`](deliverables/DELIVERABLE5.md)                                 |
| **Full build log**                  | [`docs/build-full-log.txt`](docs/build-full-log.txt)                                           |

### **Screenshots**

#### **Deliverable 1: `docker build` compiling the COBOL**

Verbose apt-get and pip lines are trimmed. The full log is in [`docs/build-full-log.txt`](docs/build-full-log.txt).

![docker build output: every build step DONE, including "RUN cobc -x -free -o /build/finance /build/finance.cbl", ending with "naming to docker.io/library/seir-cobol-lab02:gate01 done" and the image listed by docker images](docs/images/deliverable1-docker-build.png)

#### **Deliverables 2 and 3: `/health`, `/ready`, and the three JSON responses**

![smoke.sh output: healthy, ready, hostname, interest 100.00 total 1100.00, monthly_payment 100.00, decision APPROVED posted false](docs/images/deliverable2-smoke-test.png)

#### **Deliverable 4: the COBOL binary run directly, bypassing Python**

![docker exec output of the finance binary: OK|READY, OK|100.00|1100.00, OK|100.00, OK|APPROVED](docs/images/deliverable3-cobol-direct.png)

#### **Deliverable 5: broken binary, `/health` 200 while `/ready` 503**

![broken container: health=200, ready=503, body {"detail":"COBOL backend unavailable"}](docs/images/deliverable4-health-vs-ready.png)

---

## **Teardown**

Gate 01 is local only. Nothing was created outside Docker and this folder.

1. **Stop the containers.** Both were started with `--rm`, so they remove themselves when stopped.

   ```bash
   docker stop seir-lab02 seir-lab02-broken 2>/dev/null
   ```

2. **Remove the image (optional).** Keep it if you are continuing to Gate 02.

   ```bash
   docker rmi seir-cobol-lab02:gate01
   ```

3. **Remove the test virtual environment and caches (optional).** Do not delete `docs/` or `deliverables/`.

   ```bash
   rm -rf .venv .pytest_cache app/__pycache__ tests/__pycache__
   ```

---

## **Lessons Learned**

**a. Relevance to the customer.**

- **Alive is not ready.** The broken container answered `/health` with 200 while every real calculation would fail. A customer-facing load balancer has to route on `/ready`, or users get errors while dashboards look green.
- **Legacy logic can sit behind a modern API.** The COBOL program did not change. FastAPI added validation, JSON, and logging around it.
- **Prove the real component.** The direct `docker exec` run gave the same answers as the API, so the numbers came from COBOL, not from a mock.

**b. Struggles.**

- **Git Bash path conversion.** Git Bash rewrote `/usr/local/bin/finance` into `C:/Program Files/Git/...`, and `docker exec` failed. The `MSYS_NO_PATHCONV=1` prefix fixed it. Without it, Step 7 would also have tested the wrong `COBOL_BIN` path.
- **No `python3` on Windows.** A small `~/bin/python3` wrapper pinned to Python 3.14 fixed the unit-test setup. Newer interpreters had no prebuilt `pydantic-core` wheels.
- **Cached build output.** Without `--no-cache`, the `cobc` step showed as `CACHED` and the screenshot did not prove compilation.
- **Port conflict.** The broken container could not bind 8080 until the good one was stopped.

**c. Teardown and savings.** This gate ran entirely on the local machine, so it cost $0 in AWS. Teardown was stopping two auto-removing containers and optionally removing the image. There were no teardown challenges.

---

## **References**

### **Documentation**

- [**FastAPI**](https://fastapi.tiangolo.com/)
- [**GnuCOBOL**](https://gnucobol.sourceforge.io/)
- [**Docker multi-stage builds**](https://docs.docker.com/build/building/multi-stage/)
- [**Docker build reference**](https://docs.docker.com/reference/cli/docker/buildx/build/)
- [**Elastic Load Balancing target group health checks**](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html)

### **GitHub repositories**

- [**BalericaAI/SEIR-Foundations `module3/lesson2_cobol/gate01`**](https://github.com/BalericaAI/SEIR-Foundations/tree/main/module3/lesson2_cobol/gate01): course starter package.

---

## **Troubleshooting**

### **a. Programs that failed during the lab**

| **Symptom**                                                                             | Cause and fix                                                                                                                          |
| --------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| **`exec: "C:/Program Files/Git/usr/local/bin/finance": ... no such file or directory`** | Git Bash path conversion. Prefix the command with `MSYS_NO_PATHCONV=1`, or double the leading slash                                    |
| **`python3: command not found`**                                                        | Windows has no `python3`. Add the `~/bin/python3` wrapper from the runbook, then run `hash -r`                                         |
| **`pip install` fails building `pydantic-core`**                                        | The interpreter is too new for prebuilt wheels. Point `python3` at 3.14 or older, then recreate `.venv`                                |
| **`Bind for 127.0.0.1:8080 failed: port is already allocated`**                         | The good `seir-lab02` container still owns 8080. Run `docker stop seir-lab02`, or map `8081:8080` and set `BASE=http://127.0.0.1:8081` |
| **`Conflict. The container name "/seir-lab02" is already in use`**                      | Run `docker rm -f seir-lab02` or `docker rm -f seir-lab02-broken`, then rerun                                                          |
| **`docker: command not found` or `error during connect ... dockerDesktopLinuxEngine`**  | Start Docker Desktop, wait for "Engine running", and use Linux containers mode                                                         |
| **Build fails during `cobc`**                                                           | Read the compiler message in the build output. `cobol/finance.cbl` must be unmodified                                                  |
| **`/ready` returns 503 on the good container**                                          | Check `docker logs seir-lab02`. The COBOL binary or `libcob4` runtime is broken, so rebuild the image                                  |
| **HTTP 422 on POST requests**                                                           | Amounts must be nonnegative decimal strings with at most two decimals, such as `"1000.00"`. The error body names the bad field         |
| **`exec format error`**                                                                 | Architecture mismatch. Keep `--platform linux/amd64` on both build and run                                                             |
| **Cannot pull the base image**                                                          | Check registry reachability, Docker authentication, proxy, and DNS                                                                     |

### **b. Misconfiguration and version differences**

- **BuildKit output.** Docker Desktop uses BuildKit, so the classic `Successfully built` and `Successfully tagged` lines never appear. Look for `naming to docker.io/library/seir-cobol-lab02:gate01 done`.
- **Cached `cobc` step.** A rebuild without `--no-cache` shows the compile as `CACHED`.
- **PowerShell aliases.** In Windows PowerShell 5.1, `curl` is an alias for `Invoke-WebRequest`. Use Git Bash, or call `curl.exe` explicitly.
- **Expected build warnings.** `useradd warning: appuser's uid 10001 is greater than SYS_UID_MAX 999` and pip's root-user warning are harmless.

### **c. Commands used to troubleshoot**

| **Purpose**                          | Command                                                                       |
| ------------------------------------ | ----------------------------------------------------------------------------- |
| **Docker engine and architecture**   | `docker version --format '{{.Server.Os}}/{{.Server.Arch}}'`                   |
| **Who owns port 8080**               | `docker ps --format '{{.Names}} {{.Ports}}'`                                  |
| **Container startup and app events** | `docker logs seir-lab02` or `docker logs seir-lab02-broken`                   |
| **Value the app actually received**  | `docker exec seir-lab02-broken printenv COBOL_BIN`                            |
| **HTTP status only**                 | `curl -s -o /dev/null -w "ready=%{http_code}\n" http://127.0.0.1:8080/ready`  |
| **COBOL without Python**             | `MSYS_NO_PATHCONV=1 docker exec seir-lab02 /usr/local/bin/finance PING 0 0 0` |

---

## **Author and Contributors**

| **Role**           | **Name**                                 |
| ------------------ | ---------------------------------------- |
| **Author**         | T.I.Q.S.                                 |
| **Group Leader**   | John Sweeney                             |
| **Group Name**     | JerMutants - Brotherhood of the Wolfpack |
| **Cloud Platform** | Local Docker (AWS starts in Gate 02)     |
| **Lab**            | Module 3 / Lab 02 / Gate 01              |
| **Project**        | Local COBOL + FastAPI service            |
| **Version**        | 1.0                                      |
| **Last Updated**   | December 20, 2026                        |

**Contributors:**

- **T.I.Q.S.:** build, verification, screenshots, the `/ready` deliverable, and this record.
- **SEIR Foundations instructors:** lab design, starter package, and acceptance criteria.
