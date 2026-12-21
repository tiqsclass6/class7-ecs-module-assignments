# **Gate 01 Runbook — Local COBOL + FastAPI service in Docker**

**Lab:** SEIR Foundations — Module 3, Lab 02, Gate 01
**Audience:** Students starting Lab 02 (this runbook is self-contained — you do not need to have read any other document first)
**Goal:** Build a Docker image where **GnuCOBOL** performs financial calculations behind a **FastAPI** HTTP service, prove the COBOL binary is really doing the work, and demonstrate why `/ready` and `/health` are different signals.
**AWS needed:** No. Gate 01 is entirely local and incurs **zero cost**.

> **Tailored for Windows 11 + Docker Desktop + Git Bash.** Every command and expected output below was executed and captured on 2026-12-06 on that setup (Docker Desktop 29.10.1, Linux containers on `linux/amd64`, curl 8.22, Python 3.14.10). Where an output contains a value unique to your machine (container IDs, hostnames, image digests), the runbook says so.
>
> **Run every command in Git Bash** (not PowerShell or cmd) unless a step says otherwise. Two Windows-specific gotchas are handled inline and explained in [Windows notes](#windows-notes):
>
> 1. Git Bash rewrites Linux-style paths like `/usr/local/bin/finance` into `C:/Program Files/Git/...`. Commands that pass a *container* path are prefixed with `MSYS_NO_PATHCONV=1`.
> 2. Windows has no `python3` command by default. The prerequisites show a one-time setup that adds one, pinned to Python 3.14.

---

## **What you are building**

```text
curl → FastAPI :8080 → subprocess(GnuCOBOL binary) → result → JSON
```

FastAPI validates the input; a compiled COBOL program (`cobol/finance.cbl`) computes simple interest, amortized loan payments, and transfer eligibility. All data is synthetic — no real banking.

---

## **Prerequisites — check these FIRST**

- [ ] **Docker Desktop** running with **Linux containers** (WSL2 backend). Verify: `docker version` prints both a Client and a Server section, and the Server line shows `linux/amd64`:

  ```bash
  docker version --format '{{.Client.Version}} / {{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}'
  # 29.9.3 / 29.10.1 linux/amd64     (versions may differ; linux/amd64 must not)
  ```

- [ ] **Git Bash** (ships with Git for Windows).
- [ ] **curl**: `curl --version` works in Git Bash.
- [ ] **`python3` (Python 3.11–3.14) and pip** (only for the optional unit tests in Step 2). This run used **3.14**. Very new interpreters (e.g. 3.15) may not have prebuilt wheels for the pinned `pydantic`/`pydantic-core` versions, so point `python3` at 3.14 or older.
  Windows installers do not create a `python3` command. One-time setup in Git Bash: add a small `python3` script to `~/bin`, which Git Bash already has on its PATH. It runs Python 3.14 through the Windows `py` launcher:

  ```bash
  printf '#!/usr/bin/env bash\nexec py -3.14 "$@"\n' > ~/bin/python3 && chmod +x ~/bin/python3
  hash -r
  python3 --version
  # Python 3.14.10     (any 3.11–3.14 is fine)
  ```

  This `python3` works in Git Bash only. For PowerShell/cmd as well, use `uv python install 3.14 --default` instead, if you have uv.
- [ ] Port **8080** free on 127.0.0.1: `docker ps --format '{{.Names}} {{.Ports}}' | grep 8080` prints nothing.

---

## **Step 1 — Go to the Gate 01 folder**

```bash
cd ~/Documents/TheoWAF/class7/AWS/Terraform/module3-ecs-labs/seir_lab02_gate01
```

**Success check:** `ls` shows `app`, `cobol`, `deliverables`, `docs`, `Dockerfile`, `scripts`, `tests`, `requirements.txt`.

> **Run every command from this folder (the Gate 01 root), not from `docs/`.** This runbook lives in `docs/`, but all paths in its commands (`scripts/smoke.sh`, `tests/`, `requirements-dev.txt`, `.`) are relative to the Gate 01 root.

Folder layout:

```text
seir_lab02_gate01/
├── app/                 FastAPI service (main.py)
├── cobol/               GnuCOBOL source (finance.cbl)
├── scripts/             smoke.sh (Step 5)
├── tests/               mocked unit tests (Step 2)
├── deliverables/        written deliverables (DELIVERABLE5.md)
├── docs/
│   ├── RUNBOOK.md       this file
│   ├── build-full-log.txt
│   └── images/          deliverable screenshots (PNG)
├── Dockerfile
├── README.md
├── requirements.txt
└── requirements-dev.txt
```

---

## **Step 2 (optional but recommended) — Run the mocked unit tests**

These test the HTTP contract with the COBOL runner mocked; they do **not** prove COBOL compiles — that is Step 3's job.

```bash
python3 -m venv .venv
.venv/Scripts/python -m pip install -q -r requirements-dev.txt
.venv/Scripts/python -m pytest tests/ -v
```

Expected (exact, apart from timing):

```text
tests/test_api.py::test_health_does_not_depend_on_cobol PASSED           [ 11%]
tests/test_api.py::test_ready_calls_cobol PASSED                         [ 22%]
tests/test_api.py::test_interest_contract PASSED                         [ 33%]
tests/test_api.py::test_loan_contract PASSED                             [ 44%]
tests/test_api.py::test_transfer_never_posts_money PASSED                [ 55%]
tests/test_api.py::test_bad_amount_rejected_before_cobol PASSED          [ 66%]
tests/test_api.py::test_negative_amount_rejected PASSED                  [ 77%]
tests/test_api.py::test_readiness_degrades_when_binary_missing PASSED    [ 88%]
tests/test_api.py::test_info_has_hostname PASSED                         [100%]
======================== 9 passed, 1 warning in 0.54s =========================
```

**Success check:** `9 passed`. The one warning is a `DeprecationWarning` from Starlette's test client (`anyio.abc.BlockingPortal alias is deprecated`) and is normal. A pip "new release available" notice is also harmless.

---

## **Step 3 — Build the image (compiles the real COBOL)**

```bash
docker build --no-cache --progress=plain --platform linux/amd64 -t seir-cobol-lab02:gate01 .
```

- `--no-cache` forces the COBOL compile to actually run. Without it, a rebuild shows every step as `CACHED` and your screenshot will not show the compile happening.
- `--progress=plain` prints every step as plain text so the compile line is easy to find and screenshot.

The build installs GnuCOBOL in a builder stage and runs `cobc -x -free -o /build/finance finance.cbl`. Docker Desktop uses **BuildKit**, so you will **not** see the old `Successfully built` / `Successfully tagged` lines. Look for these instead:

```text
#13 [builder 5/5] RUN cobc -x -free -o /build/finance /build/finance.cbl
#13 DONE 0.5s
...
#16 naming to docker.io/library/seir-cobol-lab02:gate01 done
#16 unpacking to docker.io/library/seir-cobol-lab02:gate01 0.7s done
#16 DONE 0.9s
```

(Step numbers like `#13` and timings vary.) Two warnings during the build are expected and harmless:
`useradd warning: appuser's uid 10001 is greater than SYS_UID_MAX 999` and pip's `Running pip as the 'root' user` warning.

Confirm the image exists:

```bash
docker images seir-cobol-lab02:gate01
```

```text
IMAGE                     ID             DISK USAGE   CONTENT SIZE   EXTRA
seir-cobol-lab02:gate01   <image-id>          277MB         70.1MB
```

**Success check:** the `cobc` step ends in `DONE` (not `ERROR`), the build ends with `naming to docker.io/library/seir-cobol-lab02:gate01 done`, and the image is listed. If the build fails at the `cobc` step, the COBOL source has a problem — read the compiler message in the build output.

---

## **Step 4 — Run the service**

**Option A — foreground (as in the original lab; needs a second Git Bash window for Steps 5–7):**

```bash
docker run --rm --platform linux/amd64 --name seir-lab02 \
  -p 127.0.0.1:8080:8080 seir-cobol-lab02:gate01
```

**Option B — detached (one window; this is what was used for the capture):**

```bash
docker run -d --rm --platform linux/amd64 --name seir-lab02 \
  -p 127.0.0.1:8080:8080 seir-cobol-lab02:gate01
docker logs seir-lab02
```

Expected startup output (in the foreground terminal, or from `docker logs`):

```text
INFO:     Started server process [1]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
```

**Success check:** the `Uvicorn running` line appears and `docker ps --filter name=seir-lab02` shows the container `Up`.

---

## **Step 5 — Smoke-test all six endpoints**

(If you used Option A, run this in a second Git Bash window and `cd` to the Gate 01 folder first.)

```bash
bash scripts/smoke.sh
```

Expected (exact; only the `hostname` value varies — it is the container ID):

```text
Checking /health and /ready
{"status":"healthy"}
{"status":"ready"}
{"hostname":"c84e71b1bc04","version":"gate01"}
{"interest":"100.00","total":"1100.00","currency":"USD","method":"simple"}
{"monthly_payment":"100.00","currency":"USD"}
{"decision":"APPROVED","posted":false}
```

**Success check:** interest `100.00`, total `1100.00`, monthly payment `100.00`, decision `APPROVED` with `"posted":false`. The script uses `curl -f` with `set -e`, so any non-2xx response stops it with an error.

---

## **Step 6 — Prove COBOL is genuinely doing the work**

Run the compiled COBOL binary directly inside the container, bypassing Python entirely. **Keep the `MSYS_NO_PATHCONV=1` prefix** (see [Windows notes](#windows-notes)):

```bash
MSYS_NO_PATHCONV=1 docker exec seir-lab02 /usr/local/bin/finance PING 0 0 0
MSYS_NO_PATHCONV=1 docker exec seir-lab02 /usr/local/bin/finance INTEREST 1000.00 5.00 2
MSYS_NO_PATHCONV=1 docker exec seir-lab02 /usr/local/bin/finance LOAN 1200.00 0.00 12
MSYS_NO_PATHCONV=1 docker exec seir-lab02 /usr/local/bin/finance TRANSFER 250.00 500.00 0
```

Expected (exact, one line per command):

```text
OK|READY
OK|100.00|1100.00
OK|100.00
OK|APPROVED
```

**Success check:** the COBOL outputs match the JSON the API returned in Step 5 — the same binary produced both.

> Without the prefix, Git Bash fails with:
> `exec: "C:/Program Files/Git/usr/local/bin/finance": stat ... no such file or directory`

---

## **Step 7 — The core lesson: a live process that cannot do its job**

First stop the good container. It still owns port 8080, and the broken one cannot start until it is gone (otherwise: `Bind for 127.0.0.1:8080 failed: port is already allocated`). Either press `Ctrl-C` in the Step 4 terminal (Option A) or run the first line below (works for both options). Then start a container whose COBOL binary path is deliberately wrong. The `MSYS_NO_PATHCONV=1` prefix keeps the value exactly `/not/a/real/finance` inside the container:

```bash
docker stop seir-lab02            # works for Option A or B; skip if you already pressed Ctrl-C
MSYS_NO_PATHCONV=1 docker run -d --rm --platform linux/amd64 --name seir-lab02-broken \
  -e COBOL_BIN=/not/a/real/finance \
  -p 127.0.0.1:8080:8080 seir-cobol-lab02:gate01
```

(Drop `-d` to run it in the foreground, as in Option A.) Optionally confirm the variable arrived unchanged:

```bash
docker exec seir-lab02-broken printenv COBOL_BIN
# /not/a/real/finance
```

Then probe the two endpoints:

```bash
curl -s -o /dev/null -w "health=%{http_code}\n" http://127.0.0.1:8080/health
curl -s -o /dev/null -w "ready=%{http_code}\n"  http://127.0.0.1:8080/ready
curl -s http://127.0.0.1:8080/ready; echo
```

Expected (exact):

```text
health=200
ready=503
{"detail":"COBOL backend unavailable"}
```

The container logs show why (`docker logs seir-lab02-broken`; the request ID varies):

```text
{"event": "cobol_execution_failure", "operation": "PING", "error_type": "FileNotFoundError"}
{"event": "http_request", "request_id": "<uuid>", "path": "/ready", "method": "GET", "status": 503, "duration_ms": 1.42}
```

**Success check:** `/health` is `200` while `/ready` is `503`. The web process is alive but cannot do its actual job — this is why the load balancer in Gate 02 must health-check `/ready`, not `/health`.

---

## **Deliverables**

The README lists six deliverables; screenshot 2 covers both deliverable 2 and deliverable 3.

1. Screenshot of the successful `docker build` (showing the `RUN cobc ...` step and its `DONE` line — use `--no-cache` so it is not `CACHED`).
2. Screenshot of successful `/health` and `/ready` on the good container (Step 5).
3. JSON responses from interest, loan-payment and transfer validation (Step 5).
4. Screenshot of Step 6's direct `finance` outputs.
5. Screenshot of Step 7 (`health=200`, `ready=503`).
6. One short paragraph: why must the future ALB use `/ready` rather than only `/health`?

Where each deliverable is saved (paths relative to the Gate 01 root):

| **Deliverable**                       | File                                                                                                                                                                     |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **1. Build**                          | [`docs/images/deliverable1-docker-build.png`](images/deliverable1-docker-build.png); complete, untrimmed build output in [`docs/build-full-log.txt`](build-full-log.txt) |
| **2–3. `/health`, `/ready` and JSON** | [`docs/images/deliverable2-smoke-test.png`](images/deliverable2-smoke-test.png)                                                                                          |
| **4. Direct COBOL**                   | [`docs/images/deliverable3-cobol-direct.png`](images/deliverable3-cobol-direct.png)                                                                                      |
| **5. `/health` vs `/ready`**          | [`docs/images/deliverable4-health-vs-ready.png`](images/deliverable4-health-vs-ready.png)                                                                                |
| **6. Paragraph**                      | [`deliverables/DELIVERABLE5.md`](../deliverables/DELIVERABLE5.md)                                                                                                        |

Save any screenshots you take yourself into `docs/images/` with the same names.

---

## **Windows notes**

| **Issue**                           | What happens                                                                                                                                                                                                                                                                                      | Fix used in this runbook                                                                                                                                                                                                       |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Git Bash path conversion (MSYS)** | Any argument starting with `/` is treated as a Windows path and rewritten, e.g. `/usr/local/bin/finance` → `C:/Program Files/Git/usr/local/bin/finance`. `docker exec` then fails with exit 127. `-e COBOL_BIN=/not/a/real/finance` would also be rewritten, so Step 7 would test the wrong path. | Prefix the command with `MSYS_NO_PATHCONV=1`. Alternatively double the leading slash (`//usr/local/bin/finance`).                                                                                                              |
| **No `python3` command**            | `python3: command not found`. `python` may point to the newest installed interpreter, which can be too new for the pinned dependencies.                                                                                                                                                           | Add the `~/bin/python3` script from [Prerequisites](#prerequisites--check-these-first), then `python3 -m venv .venv` and call `.venv/Scripts/python`.                                                                          |
| **PowerShell instead of Git Bash**  | In Windows PowerShell 5.1, `curl` is an alias for `Invoke-WebRequest` and `bash scripts/smoke.sh` needs Git Bash or WSL on PATH.                                                                                                                                                                  | Use Git Bash. If you must use PowerShell, call `curl.exe` explicitly and replace each trailing `\` line continuation with PowerShell's backtick continuation character. (The PowerShell variant was not captured in this run.) |
| **BuildKit output**                 | No `Successfully built` / `Successfully tagged` lines.                                                                                                                                                                                                                                            | Look for `naming to docker.io/library/seir-cobol-lab02:gate01 done` (Step 3).                                                                                                                                                  |

---

## **Troubleshooting**

| **Symptom**                                                                                | Fix                                                                                                                                                                                                                                                                                                                    |
| ------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`docker: command not found` / `error during connect ... pipe/dockerDesktopLinuxEngine`** | Start Docker Desktop and wait until it shows "Engine running"; make sure it is in **Linux containers** mode                                                                                                                                                                                                            |
| **`exec: "C:/Program Files/Git/usr/local/bin/finance": ... no such file or directory`**    | Git Bash path conversion — prefix with `MSYS_NO_PATHCONV=1` (see [Windows notes](#windows-notes))                                                                                                                                                                                                                      |
| **`python3: command not found`**                                                           | Add the `~/bin/python3` script from Prerequisites, then run `hash -r` or open a new Git Bash window                                                                                                                                                                                                                    |
| **`pip install` fails building `pydantic-core` (Rust/maturin errors)**                     | Your interpreter is too new for prebuilt wheels. Point `python3` at an older version (edit `~/bin/python3`, e.g. `py -3.13`), then `rm -rf .venv && python3 -m venv .venv` and retry. Step 2 is optional; Steps 3–7 need no Python on the host                                                                         |
| **Build fails during `cobc`**                                                              | Read the compiler error in the build output; `cobol/finance.cbl` must be unmodified                                                                                                                                                                                                                                    |
| **Build screenshot shows `CACHED` on the `cobc` step**                                     | Rebuild with `--no-cache` (Step 3)                                                                                                                                                                                                                                                                                     |
| **`Bind for 127.0.0.1:8080 failed: port is already allocated`**                            | Another container or service owns 8080 (`docker ps --format '{{.Names}} {{.Ports}}'`). In Step 7 it is almost always the good `seir-lab02` container still running: `docker stop seir-lab02`, then rerun. Otherwise use `-p 127.0.0.1:8081:8080` and run smoke with `BASE=http://127.0.0.1:8081 bash scripts/smoke.sh` |
| **`docker: ... Conflict. The container name "/seir-lab02" is already in use`**             | `docker rm -f seir-lab02` (or `seir-lab02-broken`), then rerun                                                                                                                                                                                                                                                         |
| **`exec format error`**                                                                    | Image/host architecture mismatch; keep `--platform linux/amd64` on both build and run                                                                                                                                                                                                                                  |
| **HTTP 422 on POST requests**                                                              | Amounts must be **nonnegative decimal strings with at most 2 decimals** (e.g. `"1000.00"`, not `1000` or `"1.234"`). The error body names the bad field, e.g. `principal must be a nonnegative decimal string with up to 2 decimal places`                                                                             |
| **`/ready` returns 503 on the GOOD container**                                             | Check `docker logs seir-lab02`; the COBOL binary or `libcob4` runtime is broken — rebuild the image                                                                                                                                                                                                                    |

---

## **Cleanup**

```bash
docker stop seir-lab02 seir-lab02-broken 2>/dev/null   # if still running (they auto-remove because of --rm)
docker rmi seir-cobol-lab02:gate01                     # optional: keep it if you are continuing to Gate 02
rm -rf .venv .pytest_cache app/__pycache__ tests/__pycache__   # optional: Step 2 venv and caches (run from the Gate 01 root)
```

Do **not** delete `docs/` or `deliverables/`: they hold this runbook and your deliverables. Nothing was created outside Docker and this folder. **Next:** Gate 02 deploys this exact application to AWS.
