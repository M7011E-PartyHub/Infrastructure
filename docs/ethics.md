# Ethical analysis (REQ26)

PartyHub lets friends (16 to 30 years old, according to our target group) play together on their phones. This text
looks at what could go wrong for people, what we did about it and what we did not solve.

## 1. Content that other people write

Users can write their own question packs and make them public. That gives creativity, and it also allows insults,
hate, sexual content or private information about a real person.

- **What we did.** Any member can report a pack. Three different reports hide it at once, without waiting for a person.
  Moderators dismiss, hide or delete, and every decision is logged with a note.
- **The cost.** Automatic hiding is fast, but it can hit an innocent pack if a group reports it as revenge. We reduced this
  with: three *different* users, hiding that is reversible, owner notified through the pack status (`hiddenReason`),
  and a limit of 10 reports per user and hour.
- **What remains.** A moderator is a person with power over other people's content. Right now there is no appeal process
  besides asking a moderator. The audit log makes decisions reviewable, but we have not built a review step.

## 2. Anonymity and guests

Guests can play without an email. This protects privacy and lowers the barrier, but anonymous users are also harder to
hold responsible.

- Guests cannot create packs, share them or report, which removes the main ways to cause lasting harm.
- Their accounts disappear after about 24 hours, so there is no long-term profile.
- Trade-off: a guest who behaves badly in a room can return with a new nickname. We do not track guests across
  sessions, because tracking would defeat the purpose of anonymity.

## 3. Personal data and consent

- We keep as little as possible: no real names, no birth dates, no locations. The Content service only has ids.
- Consent is a visible choice, not a pre-ticked box, is stored with the policy version, and can be withdrawn.
- Users can download everything we have about them and delete the account. Deletion reaches every service through an
  event that is retried, so a failure does not leave data behind.
- **Trade-off:** the leaderboard is public inside a room. Players who do not want their name shown can use the statistics
  consent. This is a product choice that we should explain clearly in the interface.

## 4. Minors

The target group starts at 16, but nothing technical stops a younger person from creating an account, because we do not
ask for age. Asking for a birth date would mean collecting more personal data, which goes against data minimisation.
We accept this risk for a course project; a real service would need an age check and parental consent rules.

## 5. Fairness and competition

Rankings can create pressure and exclusion. We keep game scores inside the game and the history of a user private to that
user. The correct answers of a pack are only sent to the server and the owner, so players cannot read them from the
API and cheat.

## 6. Security as an ethical duty

Users trust us with accounts and content. SQL injection, XSS and weak authorization would break that trust. We treat the
protections in `docs/security.md` as part of the requirements, not as extras, and we test them with hostile input.

## 7. What we would do with more time

1. An appeal and review step for moderation decisions, and a notice to the pack owner.
2. A clear privacy notice inside the app, written in plain language, in the languages of the packs (en, es, sv).
3. An age check that does not collect a birth date.
4. Rate limits shared between replicas (today each pod counts for itself).
5. An independent review of the moderation rules with a few real users.
