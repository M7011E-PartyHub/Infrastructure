# Privacy, user rights and guest anonymity (REQ24–25)

How PartyHub handles personal data in the identity and data services. The User service holds the profile and consent
records; Keycloak holds the login account; the Content service holds the packs a user wrote; the Stats service
(part C) holds match history.

## What we store, and why

| Data | Service | Purpose | Legal basis |
|---|---|---|---|
| Login account (username, password hash, roles) | Keycloak | Sign in and authorize | Contract (providing the service) |
| Display name and profile | User | Show who is in a room | Contract |
| Consent history (what, when, which policy version) | User | Prove consent and its changes | Legal obligation (accountability) |
| Friends | User | Share packs and invite | Contract |
| Question packs, shares, reports | Content | The product feature | Contract |
| Match results | Stats | History and leaderboard | Consent (`statistics`) |

**Data minimisation.** No real name, no date of birth, no phone number, no location. Guests have no email. The Content
service stores only Keycloak ids, never names or emails.

## Consent

- The profile page has a consent checkbox for the terms and one for statistics.
- Each change is stored as a new row with the policy version and the time. Nothing is overwritten.
- Without accepting the terms, the profile cannot be edited.
- Withdrawing consent is as easy as giving it (same page).

## User rights

| Right (GDPR) | How the user uses it | How it is done |
|---|---|---|
| Access and portability (art. 15, 20) | Profile page, **Download my data** | `GET /api/users/me/export` returns a JSON file with the data stored about the user |
| Rectification (art. 16) | Profile page | `PUT /api/users/me` |
| Erasure (art. 17) | Profile page, **Delete my account** | `DELETE /api/users/me`: the data is removed in one database transaction, the token is blocked, the Keycloak account is deleted and `user.deleted` is published |
| Withdraw consent (art. 7) | Profile page | `PUT /api/users/me/consents` |

### What happens after `user.deleted`

| Service | Action |
|---|---|
| User | Profile, consents and friendships deleted; token blocked until it expires |
| Keycloak | Account deleted by the User service worker (retried until it works) |
| Content | Packs (with questions, shares and reports on them) deleted; shares to the user removed; reports the user made keep existing without their id; moderator ids in the audit log become empty |
| Stats | Match rows for the user deleted or anonymised (Stats service) |

The deletion is reliable: it is stored as pending work in the same transaction, and a worker retries until RabbitMQ and
Keycloak accept it. Consumers remember event ids, so a repeated event is harmless.

## Guests

- A guest plays with a nickname only. No email, no password the guest has to remember.
- The guest is a temporary Keycloak account with the `guest` role; guests cannot create packs, share or report.
- The account is deleted after about 24 hours, with the same `user.deleted` event, so their data is erased everywhere.
- The nickname travels in the token (`given_name`) and is not stored by the Content service.
- Guest creation is rate limited so it cannot be used to flood the system.

## Retention

| Data | Kept |
|---|---|
| Account, profile, packs | Until the user deletes the account |
| Consent history | Removed with the account |
| Guest account | About 24 hours |
| Moderation audit log | Kept without the moderator's id after their account is deleted (evidence of the decision, not of the person) |
| Processed event ids | Technical records, no personal data |

## Known limits

- A token that was already issued stays valid until it expires, unless the service blocks it; the User service blocks the deleted user's token.
- Backups, if any are made of the database, are not part of the course project.
- Packs made public and played by other people leave no copy in other services, because games read packs from the Content service when they start.
