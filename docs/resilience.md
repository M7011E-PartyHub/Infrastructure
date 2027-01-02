# Resilience & Fault Tolerance Evidence (Phase 5 — Grade 5)

This document records the live resilience verification of the PartyHub K3s cluster (`https://group-16-m7011e-ltu.se`), covering **Zero-Downtime Rolling Updates (Task 16)**, **Message Durability (Task 17)**, and **Chaos Testing (Task 15)**.

> **Failure Boundary Note:** All workloads run on a single Ubuntu VM (`m7011e-vm-16`), so these tests demonstrate **pod-level and broker-level resilience** (self-healing, graceful draining, and persistent messaging) rather than multi-node/VM-level high availability.

---

## 1. Zero-Downtime Rolling Updates (Task 16)

### Infrastructure & Application Safeguards
* **Base Helm Chart (`charts/partyhub-service/`):**
  * `replicaCount: 2` with `strategy.rollingUpdate.maxSurge: 1` and `maxUnavailable: 0`.
  * Guarded `PodDisruptionBudget` (`minAvailable: 1` whenever `replicaCount >= 2`).
  * `livenessProbe` and `readinessProbe` on `GET /health`.
  * `lifecycle.preStop` hook (`sleep 5`) + `terminationGracePeriodSeconds: 30` so Traefik finishes removing terminating pods from its `EndpointSlice` before `SIGTERM` closes the HTTP listener.
* **Graceful Shutdown (`stats-service`):** Handles `SIGTERM`/`SIGINT` by closing the HTTP server, draining in-flight requests, closing the RabbitMQ `EventBus`, and ending the PostgreSQL connection pool cleanly.

### Before vs. After Rolling Update Under Continuous Load
Continuous `GET https://group-16-m7011e-ltu.se/api/stats/leaderboard` requests (every 150 ms) were sent while running `kubectl rollout restart deployment/stats-service -n partyhub`:

| Run | Configuration | Duration | Completed Requests | Failed Requests |
| :--- | :--- | :--- | :--- | :--- |
| **Before** | `maxUnavailable: 0`, PDB, `SIGTERM` handler | `529.4s` | `1303` | `4` (`3× 502`, `1× 000` during Traefik endpoint propagation) |
| **After** | Added `lifecycle.preStop` (`sleep 5`) + `terminationGracePeriodSeconds: 30` | `58.8s` | `147` | **`0`** (`100% 200 OK`) |

### Evidence
* **Rollout Status:** Both replicas were replaced sequentially (`1 out of 2 new replicas` → `1 old replicas are pending termination` → `successfully rolled out`).
  ![kubectl rollout status](images/rolling-update-kubectl-rollout.png)
* **Load Test Summary:** `147/147` completed requests returned `200 OK` with `Failed: 0` (the 148th was interrupted by `Ctrl+C` stopping the loop).
  ![Rolling update load summary](images/rolling-update-load-summary.png)
* **Grafana Overview:** Traffic ramped smoothly with `p50` latency at `~3 ms` (`p99` briefly `~24 ms` during pod swap), `0` `5xx` errors (`No data` means no 5xx time series was emitted), and flat pod restart counts.
  ![Rolling update Grafana HTTP panels](images/rolling-update-grafana-http.png)
  ![Rolling update Grafana Pod panels](images/rolling-update-grafana-pods.png)

---

## 2. Message Durability (Task 17)

### Safeguards
* **RabbitMQ (`manifests/rabbitmq/`):** Deployed as a `StatefulSet` backed by a `local-path` `PersistentVolumeClaim` (`1Gi`). All exchanges (`partyhub.events`, `partyhub.dlx`) and queues (`stats.game-finished`, `stats.user-deleted`, `content.user-deleted`, `partyhub.dlq`) are `durable: true`.
* **`@partyhub/events` (`v1.2.0`):** Publishes with `persistent: true` (`deliveryMode: 2`) over a RabbitMQ `ConfirmChannel` (`createConfirmChannel()`), awaiting broker confirmation before resolving `publish()`. Consumers use manual `ack`/`nack` with `prefetch(1)` and PostgreSQL-backed idempotency (`PostgresIdempotencyStore` + `ON CONFLICT (id) DO NOTHING`).

### Live Verification (Broker Restart + Mid-Flight Consumer Kill)
1. **Part A — RabbitMQ Broker Restart:** Paused `stats-service` (`replicas=0`), published **10** confirmed `game.finished` events (`Batch A`), verified `stats.game-finished` held `10` durable messages, deleted `rabbitmq-0`, and confirmed all **10/10** messages survived on disk after `rabbitmq-0` restarted.
2. **Part B — Mid-Flight Consumer Restart:** Scaled `stats-service` back to `2` replicas, published **10** more confirmed events (`Batch B`, 1s apart), and deleted consumer pod `stats-service-58dd96d9b8-b2wlk` mid-flight.
3. **Result:** All queues drained to `0` (including `partyhub.dlq`), and `statsdb` recorded **`20/20` games** and **`20/20` player scores** with **0 events lost** and **0 duplicates**.

### Evidence
* **Publisher Confirms (`@partyhub/events#v1.2.0`):**
  ![Publisher confirms output](images/durability-publisher-confirms.png)
* **RabbitMQ Restart Durability (`10` messages before and after `rabbitmq-0` deletion):**
  ![RabbitMQ restart durability](images/durability-rabbitmq-restart.png)
* **Mid-Flight Consumer Kill & PostgreSQL Verification (`20/20` saved, `0` DLQ):**
  ![Consumer kill and DB verification](images/durability-consumer-kill-db.png)

---

## 3. Chaos Testing (Task 15)

### Script (`scripts/chaos-test.sh`)
`scripts/chaos-test.sh` selects a random running microservice pod in `partyhub` (`-l app.kubernetes.io/instance`) every `20s` for `4` rounds, deletes it with `--wait=false`, and verifies self-healing after the final round.

### Live Run Under Continuous API & Frontend Load
While sending continuous requests alternating between `https://group-16-m7011e-ltu.se/api/stats/leaderboard` and `https://group-16-m7011e-ltu.se/`:

* **Pods Deleted:**
  1. `game-service-59c6c4648d-rmblr`
  2. `stats-service-58dd96d9b8-hnpsk` *(active load target)*
  3. `user-service-cc8dfffc7-tj5br`
  4. `user-service-cc8dfffc7-pf8g6`
* **Result:** **`262/262` completed requests returned `200 OK` (`Failed: 0`)** over `108.7s`. All 12 microservice pods across all 6 services self-healed to `1/1 Running` with `0` container restarts and no cascading failures.

### Evidence
* **Chaos Script Output & Post-Chaos Self-Healing:**
  ![Chaos script output](images/chaos-script-output.png)
* **Continuous Load Summary (`262/262` `200 OK`, `Failed: 0`):**
  ![Chaos load summary](images/chaos-load-summary.png)
* **Grafana Overview:** Captures the `~46 ms` `p99` spike at `04:06` when `stats-service` was deleted, `p50` steady at `~3 ms`, `0` `5xx` errors (`No data`), and stable cluster CPU/memory.
  ![Chaos Grafana HTTP panels](images/chaos-grafana-http.png)
  ![Chaos Grafana Pod panels](images/chaos-grafana-pods.png)