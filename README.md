# PartyHub — Infrastructure & GitOps

Central Kubernetes (K3s), Helm, CI/CD, Argo CD, and local development repository for **PartyHub** (LTU M7011E — Group 16).

- **Production URL:** https://group-16-m7011e-ltu.se
- **K3s Namespace:** `partyhub`
- **GitHub Organization:** https://github.com/M7011E-PartyHub

## Repositories

| Repository | Responsibility |
| --- | --- |
| [`Infrastructure`](https://github.com/M7011E-PartyHub/Infrastructure) | Shared Helm chart, K3s manifests, Argo CD apps, reusable CI workflow, local Docker Compose, ops docs |
| [`partyhub-events`](https://github.com/M7011E-PartyHub/partyhub-events) | Shared TypeScript RabbitMQ client (`@partyhub/events`) with typed envelopes, publisher confirms, auto-reconnect, and idempotency |
| [`frontend`](https://github.com/M7011E-PartyHub/frontend) | React + Vite + TypeScript SPA (Keycloak OIDC auth, game screens, stats UI) |
| [`user-service`](https://github.com/M7011E-PartyHub/user-service) | User profiles, GDPR consent/export/deletion (`user.deleted` publisher) |
| [`room-service`](https://github.com/M7011E-PartyHub/room-service) | 5-letter room codes, lobby REST API, Redis room state |
| [`game-service`](https://github.com/M7011E-PartyHub/game-service) | Real-time Socket.IO game engine, Redis state/locks (`game.finished` publisher) |
| [`content-service`](https://github.com/M7011E-PartyHub/content-service) | User-created question packs and moderation (`user.deleted` consumer) |
| [`stats-service`](https://github.com/M7011E-PartyHub/stats-service) | Leaderboards and match history (`game.finished` & `user.deleted` consumer) |

## Repository Structure

```text
Infrastructure/
├── .github/workflows/service-ci.yml   # Reusable CI/CD workflow (test, build, push GHCR, bump Helm tag)
├── argocd/                            # Argo CD Application manifests & private-repo setup guide
├── charts/partyhub-service/           # Shared base Helm chart (2 replicas, RollingUpdate, PDB, preStop, probes, limits, ServiceMonitor)
├── deploy/local/                      # Local Docker Compose (Postgres, Redis, RabbitMQ, Keycloak)
├── docs/                              # Operational runbooks (TLS renewal, secrets, resilience evidence & screenshots)
├── manifests/
│   ├── ingress/                       # Unified Traefik Ingress & HTTP-to-HTTPS redirect middleware
│   ├── keycloak/                      # K3s Keycloak deployment & partyhub realm
│   ├── monitoring/                    # Prometheus & Grafana (kube-prometheus-stack) values & access guide
│   ├── postgres/                      # K3s PostgreSQL StatefulSet (keycloak, userdb, contentdb, statsdb)
│   ├── rabbitmq/                      # K3s RabbitMQ StatefulSet, topology definitions, DLQ
│   └── redis/                         # K3s Redis deployment
├── scripts/
│   └── chaos-test.sh                  # Chaos script deleting random microservice pods under load
└── values/                            # Per-service Helm values (image tags auto-bumped by CI)
```

---

## Architecture Diagrams (C4 — REQ16)

### Level 1: System Context

```mermaid
flowchart TB
    Player["Player / Host<br/>(Mobile or Desktop Browser)"]
    Mod["Moderator / Admin<br/>(Browser)"]
    PartyHub["PartyHub Platform<br/>(K3s Cluster — group-16-m7011e-ltu.se)"]
    LE["Let's Encrypt<br/>(ACME HTTP-01 TLS)"]

    Player -->|"Plays games, views stats,<br/>manages profile (HTTPS / WSS)"| PartyHub
    Mod -->|"Moderates question packs (HTTPS)"| PartyHub
    PartyHub -->|"Issues & renews TLS certs<br/>via cert-manager"| LE
```

### Level 2: Container Diagram (K3s `partyhub` Namespace)

```mermaid
flowchart TB
    Browser["Browser<br/>(React SPA)"]
    Traefik["Traefik Ingress<br/>(TLS + HTTPS Redirect)"]

    subgraph K3s ["K3s Cluster — Namespace: partyhub"]
        FE["frontend<br/>(Nginx SPA)"]
        KC["Keycloak<br/>(/auth — OIDC / JWKS)"]
        US["user-service<br/>(/api/users)"]
        RS["room-service<br/>(/api/rooms)"]
        GS["game-service<br/>(/api/games, /ws)"]
        CS["content-service<br/>(/api/content)"]
        SS["stats-service<br/>(/api/stats)"]

        PG[("PostgreSQL<br/>keycloak, userdb,<br/>contentdb, statsdb")]
        RD[("Redis<br/>Rooms, Game State,<br/>Pub/Sub, Locks")]
        RMQ[("RabbitMQ<br/>partyhub.events + DLQ")]
    end

    Browser -->|"HTTPS / WSS"| Traefik
    Traefik -->|"/"| FE
    Traefik -->|"/auth"| KC
    Traefik -->|"/api/users"| US
    Traefik -->|"/api/rooms"| RS
    Traefik -->|"/api/games & /ws"| GS
    Traefik -->|"/api/content"| CS
    Traefik -->|"/api/stats"| SS

    KC --> PG
    US --> PG
    CS --> PG
    SS --> PG
    RS --> RD
    GS --> RD
    GS -->|"REST packs"| CS

    US -->|"pub: user.deleted"| RMQ
    GS -->|"pub: game.finished"| RMQ
    RMQ -->|"sub: user.deleted"| CS
    RMQ -->|"sub: game.finished,<br/>user.deleted"| SS
```

### Level 3: Component Diagram (`stats-service`)

```mermaid
flowchart LR
    Traefik["Traefik Ingress<br/>(/api/stats)"]
    RMQ["RabbitMQ<br/>(partyhub.events)"]
    KC["Keycloak JWKS"]
    PG[("PostgreSQL<br/>(statsdb)")]

    subgraph StatsService ["stats-service (Node.js + TypeScript)"]
        Routes["Express REST Routes<br/>/health, /metrics, /docs,<br/>/api/stats/leaderboard,<br/>/api/stats/me/history"]
        Auth["JWT Auth Middleware<br/>(JWKS Verification)"]
        Bus["@partyhub/events Client<br/>(stats.game-finished,<br/>stats.user-deleted)"]
        Idem["PostgresIdempotencyStore<br/>(processed_events)"]
        Repo["Stats Repository<br/>(games, player_scores)"]
    end

    Traefik --> Routes
    Routes --> Auth
    Auth -->|"Verify RS256"| KC
    Routes --> Repo
    RMQ --> Bus
    Bus --> Idem
    Bus --> Repo
    Idem -->|"ON CONFLICT DO NOTHING"| PG
    Repo --> PG
```

---

## CI/CD & GitOps Flow

1. Merging to `main` in any service repository triggers `.github/workflows/ci.yml`, which calls `M7011E-PartyHub/Infrastructure/.github/workflows/service-ci.yml@main`.
2. The reusable workflow runs `npm ci` and `npm test`, builds and pushes the Docker image to `ghcr.io/m7011e-partyhub/<service>:<sha>`, and updates `image.tag` in `values/<service>.yaml`.
3. **Argo CD** (`argocd/applications.yaml`) watches `Infrastructure` and automatically syncs, prunes, and self-heals the Helm release in the `partyhub` namespace.

---

## Operations Documentation

- **TLS & Certificate Renewal (REQ23):** [`docs/tls-renewal.md`](docs/tls-renewal.md)
- **Kubernetes Secrets Setup:** [`docs/secrets.md`](docs/secrets.md)
- **Argo CD Private Repo Setup:** [`argocd/README.md`](argocd/README.md)
- **Monitoring (Prometheus & Grafana):** [`manifests/monitoring/README.md`](manifests/monitoring/README.md)
- **Resilience (Chaos, Zero-Downtime & Durability Evidence):** [`docs/resilience.md`](docs/resilience.md) · [`scripts/chaos-test.sh`](scripts/chaos-test.sh)

---

## Local Environment (Identity & Data)

Run from `deploy/local/` (or the repo root if `docker-compose.yml` is located there):

### Start

```bash
cp .env.example .env
docker compose up -d
docker compose logs -f keycloak   # wait for "Running the server in development mode"
```

- **Keycloak admin console:** http://localhost:8080 (`admin` / `admin`) → realm **partyhub**
- **RabbitMQ UI:** http://localhost:15672 (user/password from `.env`)
- **Postgres:** `localhost:5432`, databases `keycloak`, `userdb`, `contentdb`, `statsdb`
- **Redis:** `localhost:6379` (for `room-service` and `game-service`)

### Test Users (password: `password`)

| user | roles |
| --- | --- |
| `alice` | `player` |
| `bob` | `player`, `host` |
| `mod` | `player`, `moderator` |
| `boss` | `player`, `admin` |

### Get a Token (dev only, direct grant enabled on `partyhub-web`)

```bash
curl -s -X POST http://localhost:8080/realms/partyhub/protocol/openid-connect/token \
  -d grant_type=password -d client_id=partyhub-web \
  -d username=alice -d password=password | jq -r .access_token
```

Decode the token at https://jwt.io and check `realm_access.roles`, `iss`, `sub`. You can also run the automated verification script:

```bash
python3 scripts/verify_tokens.py
```

Useful URLs for local services:
- **Issuer:** `http://localhost:8080/realms/partyhub`
- **JWKS:** `http://localhost:8080/realms/partyhub/protocol/openid-connect/certs`
- **OIDC discovery:** `http://localhost:8080/realms/partyhub/.well-known/openid-configuration`

### Reset Everything

`init.sql` only runs when the Postgres volume is first created, so after pulling new databases (e.g. `statsdb`) you must recreate it:

```bash
docker compose down -v
```

### Keycloak Realm Import (`--import-realm`)
> **Note:** Keycloak's `--import-realm` only imports `manifests/keycloak/realm-partyhub.json` on initial bootstrap when the `partyhub` realm does not exist yet. Subsequent changes to the `keycloak-realm` ConfigMap will not update the running realm—apply updates via the Keycloak Admin Console (port-forwarded) or by re-importing into a fresh `keycloak` database. See [`docs/secrets.md`](docs/secrets.md) for the required Kubernetes Secrets.