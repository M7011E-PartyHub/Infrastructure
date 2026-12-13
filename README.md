# PartyHub – Part B: Identity and data (local environment)

## Start
```bash
cp .env.example .env
docker compose up -d
docker compose logs -f keycloak   # wait for "Running the server in development mode"
```
- Keycloak admin console: http://localhost:8080  (admin / admin)  -> realm **partyhub**
- RabbitMQ UI: http://localhost:15672  (user/password from .env)
- Postgres: localhost:5432, databases `keycloak`, `userdb`, `contentdb`, `statsdb`
- Redis: localhost:6379 (for room-service and game-service)

## Test users (password: `password`)
| user  | roles            |
|-------|------------------|
| alice | player           |
| bob   | player, host     |
| mod   | player, moderator|
| boss  | player, admin    |

## Get a token (dev only, direct grant enabled on partyhub-web)
```bash
curl -s -X POST http://localhost:8080/realms/partyhub/protocol/openid-connect/token \
  -d grant_type=password -d client_id=partyhub-web \
  -d username=alice -d password=password | jq -r .access_token
```
Decode the token at https://jwt.io and check `realm_access.roles`, `iss`, `sub`.

Useful URLs for the services:
- Issuer:  http://localhost:8080/realms/partyhub
- JWKS:    http://localhost:8080/realms/partyhub/protocol/openid-connect/certs
- OIDC discovery: http://localhost:8080/realms/partyhub/.well-known/openid-configuration

## Reset everything
`init.sql` only runs when the Postgres volume is first created, so after pulling new databases (e.g. `statsdb`) you must recreate it:
```bash
docker compose down -v
```
### Keycloak Realm Import (`--import-realm`)
> **Note:** Keycloak's `--import-realm` only imports `manifests/keycloak/realm-partyhub.json` on initial bootstrap when the `partyhub` realm does not exist yet. Subsequent changes to the `keycloak-realm` ConfigMap will not update the running realm—apply updates via the Keycloak Admin Console (port-forwarded) or by re-importing into a fresh `keycloak` database. See [`docs/secrets.md`](docs/secrets.md) for the required Kubernetes Secrets.