# Realtime Database rules: Security Hardening V1

**Nothing here is published automatically.** Rules are only ever published by the owner, in the
Firebase console or with an explicit CLI command, after review. There is deliberately no
`firebase.json` at the repository root that points at these files.

| File | What it is |
|---|---|
| `build_rules.py` | The single source. Run `python3 rules/build_rules.py` to regenerate both JSON files. Don't hand-edit the JSON. |
| `database.rules.final.json` | V1 final rules (schema v2 only). Legacy games are denied. |
| `database.rules.transitional.json` | Final rules **plus** today's behaviour for legacy games (no `meta`), so old app versions keep working during the switch-over. A game with `meta` can never use the legacy branch. |
| `previous/production.observed.json` | Production rules as observed in the console on 2026-12-03 (rollback target). |
| `previous/staging.observed.json` | Staging rules as observed on 2026-12-03 (rollback target; includes the `players` grant). |

## Model (see issue #10)
- **Owner** = `games/$code/meta/owner`. It is create-once, only on a brand-new code, and immutable even for the owner. Only the owner deletes the whole game.
- **Members** (`player` / `spectator`) are written by the owner (after a join request), or self-written with the owner-issued invitation key. The rules engine reads `secret/joinKey`; only the owner's client can.
- **Claims** `{uid, dev}`: take only when empty and you are a player member; re-take by the same account on another device; release by the holder or the owner.
- **State** is written **only by the owner** (host-authoritative). `rev` must be +1 and `by` must be the owner uid. Guests send `intents/$id` only for a side they hold.
- **Undo** diffs and intents are owner-only reads; results are readable only by their recipient.
- **Camera** `cams/$code` is the same account only.
- **`users/$uid`** stays owner-only, with light shape checks that never lock out existing data. **`players`** is retired (no grant).

## Caps (provisional until Phase 4 measurement)
`state/match` ≤ 400,000 chars, undo diff ≤ 64,000, session record ≤ 400,000, intent calls ≤ 2,048.
Legacy (transitional only): `state/match`/`hist` ≤ 8,000,000 (measured today: up to ~728 KB per write).
The Realtime Database can only measure **string** length in rules, so object-shaped data (e.g. `users/*/history`) can't be size-capped by rules.

## Tests (emulator only; `demo-` project ids can never reach a real project)
```
cd tests && npm install
npm run rules    # S1–S12 against final AND transitional + legacy/transitional checks
npm run compat   # S13: the current production client (git BASE) under transitional (works) and final (refused)
```
