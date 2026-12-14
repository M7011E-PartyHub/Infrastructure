# Kubernetes Secrets (`partyhub` namespace)

All credentials are created directly in the K3s cluster as Kubernetes Secrets and are **never committed to Git**. Replace every `<PLACEHOLDER>` below with strong alphanumeric passwords (avoid `@`, `:`, `/`, `?`, and `#` so connection URLs do not break) before running on the VM.

## Summary of Required Secrets

| Secret Name | Keys | Used By |
| --- | --- | --- |
| `postgres-credentials` | `POSTGRES_USER`, `POSTGRES_PASSWORD` | `StatefulSet/postgres` |
| `keycloak-credentials` | `KC_DB_USERNAME`, `KC_DB_PASSWORD`, `KC_BOOTSTRAP_ADMIN_USERNAME`, `KC_BOOTSTRAP_ADMIN_PASSWORD` | `Deployment/keycloak` |
| `rabbitmq-definitions` | `definitions.json` | `StatefulSet/rabbitmq` |
| `user-service-secrets` | `RABBITMQ_URL`, `DATABASE_URL` | `user-service` |
| `game-service-secrets` | `RABBITMQ_URL` | `game-service` |
| `content-service-secrets` | `RABBITMQ_URL`, `DATABASE_URL` | `content-service` |
| `stats-service-secrets` | `RABBITMQ_URL`, `DATABASE_URL` | `stats-service` |

---

## 1. PostgreSQL (`postgres-credentials`)

```bash
kubectl --kubeconfig ~/.kube/config create secret generic postgres-credentials \
  -n partyhub \
  --from-literal=POSTGRES_USER=partyhub \
  --from-literal=POSTGRES_PASSWORD="<POSTGRES_PASSWORD>"
```

## 2. Keycloak (`keycloak-credentials` & `keycloak-realm` ConfigMap)

```bash
kubectl --kubeconfig ~/.kube/config create secret generic keycloak-credentials \
  -n partyhub \
  --from-literal=KC_DB_USERNAME=partyhub \
  --from-literal=KC_DB_PASSWORD="<POSTGRES_PASSWORD>" \
  --from-literal=KC_BOOTSTRAP_ADMIN_USERNAME=kcadmin \
  --from-literal=KC_BOOTSTRAP_ADMIN_PASSWORD="<KEYCLOAK_ADMIN_PASSWORD>"

kubectl --kubeconfig ~/.kube/config create configmap keycloak-realm \
  -n partyhub \
  --from-file=realm-partyhub.json=manifests/keycloak/realm-partyhub.json
```

> **Note on `--import-realm`:** Keycloak only imports `realm-partyhub.json` on initial bootstrap when the `partyhub` realm does not yet exist in PostgreSQL. Later ConfigMap updates will not overwrite the running realm; apply changes in the Keycloak Admin Console (via `kubectl port-forward`) or re-import into a clean `keycloak` database.

## 3. RabbitMQ (`rabbitmq-definitions`)

Generate a SHA-256 hash using `rabbitmqctl hash_password "<RABBITMQ_PASSWORD>"`, insert it into a temporary copy of `manifests/rabbitmq/definitions.example.json`, create the Secret, and delete the temporary file:

```bash
kubectl --kubeconfig ~/.kube/config create secret generic rabbitmq-definitions \
  -n partyhub \
  --from-file=definitions.json=./definitions.json
rm ./definitions.json
```

## 4. Microservice Secrets (`*-service-secrets`)

Mounted via `envFrom` in `values/<service>.yaml`:

```bash
kubectl --kubeconfig ~/.kube/config create secret generic user-service-secrets \
  -n partyhub \
  --from-literal=RABBITMQ_URL="amqp://partyhub:<RABBITMQ_PASSWORD>@rabbitmq:5672" \
  --from-literal=DATABASE_URL="postgresql://partyhub:<POSTGRES_PASSWORD>@postgres:5432/userdb"

kubectl --kubeconfig ~/.kube/config create secret generic game-service-secrets \
  -n partyhub \
  --from-literal=RABBITMQ_URL="amqp://partyhub:<RABBITMQ_PASSWORD>@rabbitmq:5672"

kubectl --kubeconfig ~/.kube/config create secret generic content-service-secrets \
  -n partyhub \
  --from-literal=RABBITMQ_URL="amqp://partyhub:<RABBITMQ_PASSWORD>@rabbitmq:5672" \
  --from-literal=DATABASE_URL="postgresql://partyhub:<POSTGRES_PASSWORD>@postgres:5432/contentdb"

kubectl --kubeconfig ~/.kube/config create secret generic stats-service-secrets \
  -n partyhub \
  --from-literal=RABBITMQ_URL="amqp://partyhub:<RABBITMQ_PASSWORD>@rabbitmq:5672" \
  --from-literal=DATABASE_URL="postgresql://partyhub:<POSTGRES_PASSWORD>@postgres:5432/statsdb"
```