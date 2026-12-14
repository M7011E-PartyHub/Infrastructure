# Identity and data services: security (REQ19–21)

Covers Keycloak, the User service and the Content service (part B). Per-service details:
`user-service/docs/` and `content-service/docs/security.md`.

## Threat summary

| Threat | Protection | Where |
|---|---|---|
| Stolen or forged token | Services verify the RS256 signature with the Keycloak JWKS, plus issuer and expiry. `alg: none`, wrong issuer, wrong key and expired tokens are rejected and tested. | Every service |
| A player does something reserved for a role | Roles from `realm_access.roles` (`guest`, `player`, `host`, `moderator`, `admin`) are checked per route; ownership is checked per object. | Every service |
| SQL injection | Bind parameters only; ids validated as UUID; strict body schemas; enums for query values. Tests send injection payloads through every input. | User, Content |
| Stored XSS | Plain-text fields are sanitised on input (markup, control and bidi characters removed) and React escapes on output; no `dangerouslySetInnerHTML`. | Content, frontend |
| Mass assignment (client sets `ownerId`, `status`) | Strict schemas reject unknown fields; the owner always comes from the token. | Content |
| Abuse and flooding | Per-user limits per hour for creating packs and reports; limits per pack (50 questions, 50 shares) and per user (50 packs); guest creation is rate limited. | Content, User |
| Brigading (several accounts report a pack to remove it) | Automatic hiding is reversible, needs three different users, and a moderator can restore it. Decisions are logged. | Content |
| Leaking private data | A private pack answers 404 to outsiders. Correct answers are only returned to the owner, hosts and moderators. | Content |
| Lost deletion (RabbitMQ or Keycloak down during erasure) | Transactional outbox in the User service: the deletion is retried until it is published. Consumers are idempotent. | User, Content |
| Secrets in Git | `.env` is ignored; passwords and client secrets go to Kubernetes Secrets. The guest client secret must be changed before deploy. | Infrastructure |

## Keycloak

- Realm `partyhub`, public client `partyhub-web` with **PKCE** (no client secret in the browser).
- Roles: `guest`, `player` (default for every new user), `host`, `moderator`, `admin`.
- Guests are temporary Keycloak accounts with only the `guest` role, so every service validates one issuer.
- In K3s the realm's `frontendUrl` must be the public URL, and every service must be configured with the same issuer.

## Rules for new code

1. Never concatenate a request value into SQL. Use `$1, $2, ...`.
2. Validate every body, query and path parameter with a schema before use.
3. Render user text as text. Never as HTML.
4. Check the role first, then the ownership, then act. Answer 404 for what the caller must not know exists.
5. Do not log tokens, passwords or full request bodies.
