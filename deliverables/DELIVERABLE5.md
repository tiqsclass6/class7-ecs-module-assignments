# **Deliverable 6 — Why the ALB must use `/ready` rather than only `/health`**

**Student:** T.I.Q.S.

`/health` only tells you the web process is running. It does not tell you whether the service can do its job. In Step 7, I started a container whose COBOL binary path was broken on purpose. `/health` still returned `200`, but `/ready`, which runs the COBOL binary with a `PING`, returned `503 {"detail":"COBOL backend unavailable"}`, so every real calculation request would have failed. If the Gate 02 Application Load Balancer only checked `/health`, it would keep marking that task healthy and sending customer traffic to it. Users would get errors while the dashboards showed everything as fine. When the ALB health check uses `/ready`, it marks the task unhealthy and stops sending it traffic, and ECS replaces the task automatically. `/health` is still useful for checking that the process is alive, but `/ready` is what decides whether a task should receive traffic.
