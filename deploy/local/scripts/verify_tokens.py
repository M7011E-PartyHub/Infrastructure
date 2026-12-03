#!/usr/bin/env python3
"""Verify Keycloak tokens and roles for the PartyHub realm (stdlib only).

Run from deploy/local after `docker compose up -d`:
    python3 scripts/verify_tokens.py

Optional environment variables:
    KC_URL (default http://localhost:8080), KC_REALM (partyhub),
    KC_CLIENT (partyhub-web), TEST_PASSWORD (password)
Admin credentials for the "new user gets default role" check are read from
../.env (KEYCLOAK_ADMIN / KEYCLOAK_ADMIN_PASSWORD) or from the environment.
Exit code: 0 if every check passed, 1 otherwise.
"""
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

KC_URL = os.environ.get("KC_URL", "http://localhost:8080").rstrip("/")
REALM = os.environ.get("KC_REALM", "partyhub")
CLIENT = os.environ.get("KC_CLIENT", "partyhub-web")
PASSWORD = os.environ.get("TEST_PASSWORD", "password")
EXPECTED_LIFESPAN = 900  # accessTokenLifespan in realm-partyhub.json

USERS = {
    "alice": {"has": {"player"}, "not": {"host", "moderator", "admin"}},
    "bob": {"has": {"player", "host"}, "not": {"moderator", "admin"}},
    "mod": {"has": {"player", "moderator"}, "not": {"host", "admin"}},
    "boss": {"has": {"player", "admin"}, "not": {"host", "moderator"}},
}

results = []


def check(name, ok, detail=""):
    results.append(ok)
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {name}" + (f"  ({detail})" if detail else ""))


def skip(name, detail):
    print(f"[SKIP] {name}  ({detail})")


def load_env():
    env = {}
    path = Path(__file__).resolve().parent.parent / ".env"
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip()
    return env


def lower_headers(headers):
    """Header names are case-insensitive (HTTP/2 sends them lowercase), so normalise them."""
    return {k.lower(): v for k, v in headers.items()}


def http(method, url, data=None, headers=None, form=False):
    body = None
    hdrs = dict(headers or {})
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            hdrs["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, lower_headers(resp.headers), resp.read()
    except urllib.error.HTTPError as err:
        return err.code, lower_headers(err.headers), err.read()
    except urllib.error.URLError as err:
        return 0, {}, str(err).encode()


def as_json(raw):
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return {}


def decode_jwt(token):
    payload = token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))


def get_token(realm, client, username, password):
    url = f"{KC_URL}/realms/{realm}/protocol/openid-connect/token"
    form = {"grant_type": "password", "client_id": client,
            "username": username, "password": password}
    status, _, raw = http("POST", url, form, form=True)
    return status, as_json(raw)


def main():
    env = load_env()
    admin_user = os.environ.get("KEYCLOAK_ADMIN", env.get("KEYCLOAK_ADMIN", "admin"))
    admin_pass = os.environ.get("KEYCLOAK_ADMIN_PASSWORD", env.get("KEYCLOAK_ADMIN_PASSWORD", "admin"))
    issuer = f"{KC_URL}/realms/{REALM}"

    print(f"Keycloak: {KC_URL}  realm: {REALM}  client: {CLIENT}\n")

    print("== 1. Discovery and signing keys ==")
    status, _, raw = http("GET", f"{issuer}/.well-known/openid-configuration")
    check("OIDC discovery answers 200", status == 200, f"HTTP {status}")
    if status != 200:
        print("\nKeycloak is not reachable or the realm was not imported. Stopping.")
        return 1
    disc = as_json(raw)
    check("Issuer matches the realm URL", disc.get("issuer") == issuer, disc.get("issuer"))
    status, _, raw = http("GET", disc.get("jwks_uri", f"{issuer}/protocol/openid-connect/certs"))
    keys = as_json(raw).get("keys", [])
    check("JWKS has an RS256 signing key",
          status == 200 and any(k.get("alg") == "RS256" and k.get("use") == "sig" for k in keys),
          f"{len(keys)} keys")

    print("\n== 2. Tokens and roles of the test users ==")
    for username, rule in USERS.items():
        status, body = get_token(REALM, CLIENT, username, PASSWORD)
        token = body.get("access_token")
        check(f"{username}: token issued", status == 200 and bool(token), f"HTTP {status}")
        if not token:
            continue
        claims = decode_jwt(token)
        roles = set(claims.get("realm_access", {}).get("roles", []))
        check(f"{username}: issuer is the realm", claims.get("iss") == issuer, claims.get("iss"))
        check(f"{username}: preferred_username", claims.get("preferred_username") == username)
        check(f"{username}: has {sorted(rule['has'])}", rule["has"] <= roles)
        check(f"{username}: does not have {sorted(rule['not'])}", not (rule["not"] & roles),
              "roles: " + ", ".join(sorted(roles)))
        lifespan = claims.get("exp", 0) - claims.get("iat", 0)
        check(f"{username}: access token lifespan {EXPECTED_LIFESPAN}s", lifespan == EXPECTED_LIFESPAN,
              f"{lifespan}s")

    print("\n== 3. Rejections ==")
    status, body = get_token(REALM, CLIENT, "alice", "wrong-password")
    check("Wrong password is rejected", status == 401, f"HTTP {status} {body.get('error', '')}")
    status, body = get_token(REALM, "no-such-client", "alice", PASSWORD)
    check("Unknown client is rejected", status in (400, 401), f"HTTP {status} {body.get('error', '')}")

    print("\n== 4. New users get the default role (player) ==")
    status, body = get_token("master", "admin-cli", admin_user, admin_pass)
    admin_token = body.get("access_token")
    if not admin_token:
        skip("Default role of a new user", f"admin login failed (HTTP {status}); check KEYCLOAK_ADMIN in .env")
    else:
        auth = {"Authorization": f"Bearer {admin_token}"}
        name = "tmp-" + uuid.uuid4().hex[:8]
        temp_pass = "Tmp-" + uuid.uuid4().hex[:12]
        payload = {"username": name, "enabled": True, "email": f"{name}@example.com",
                   "emailVerified": True, "firstName": "Tmp", "lastName": "User",
                   "credentials": [{"type": "password", "value": temp_pass, "temporary": False}]}
        status, headers, raw = http("POST", f"{KC_URL}/admin/realms/{REALM}/users", payload, auth)
        check("Temporary user created", status == 201, f"HTTP {status} {raw[:120].decode(errors='ignore') if status != 201 else ''}")
        if status == 201:
            user_id = headers.get("location", "").rstrip("/").rsplit("/", 1)[-1]
            try:
                status, body = get_token(REALM, CLIENT, name, temp_pass)
                token = body.get("access_token")
                roles = set(decode_jwt(token).get("realm_access", {}).get("roles", [])) if token else set()
                check("New user token contains role player", "player" in roles,
                      "roles: " + ", ".join(sorted(roles)))
            finally:
                status, _, _ = http("DELETE", f"{KC_URL}/admin/realms/{REALM}/users/{user_id}", headers=auth)
                check("Temporary user deleted", status == 204, f"HTTP {status}")

    passed = sum(results)
    print(f"\n{passed}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
