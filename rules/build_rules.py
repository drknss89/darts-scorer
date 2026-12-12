#!/usr/bin/env python3
"""Generates the Security Hardening V1 Realtime Database rules from one spec.

  python3 rules/build_rules.py      -> rules/database.rules.final.json
                                       rules/database.rules.transitional.json

final         : schema v2 only (games with meta). Legacy (pre-V1) games are denied.
transitional  : final + legacy games (no meta) keep today's behaviour so old app
                versions can finish their games during the switch-over.
                A game that has meta can never use the legacy branch.

Do not edit the JSON files by hand; edit this file and regenerate.
"""
import json, os

CODE_RE = "/^[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{4}$/"      # same alphabet as newCode()
KEY_RE = "/^[ABCDEFGHJKMNPQRSTUVWXYZ2-9]{24}$/"      # invitation keys: 24 chars, crypto-random (~119 bits)
SIDE_RE = "/^[0-7]$/"                                # up to 8 sides
ID_RE = "/^[A-Za-z0-9_-]{1,40}$/"                    # push ids, match ids
REV_RE = "/^[0-9]{1,9}$/"
DEV_RE = "/^[A-Za-z0-9_-]{1,16}$/"                   # device ids (presence per device)

# Provisional caps (characters). Phase 4 re-measures the V1 shape on the longest
# allowed formats and sets each cap to 2x the measured maximum (design §C, AC B3).
CAP_MATCH = 400000     # state/match JSON string: since Phase 4B only the newest turn-log entries (measured max ~9 KB)
CAP_DIFF = 64000       # one reverse undo diff
CAP_REC = 400000       # session/games/$id record JSON string
CAP_CALLS = 2048       # one intent's call list JSON string
CAP_BLOCK = 64000      # Phase 4B: one archived turn-log block arc/$mid/$i (40 entries)
ARC_MAX = 99999        # Phase 4B: most archived blocks per match
CAP_LEGACY = 8000000   # transitional only: legacy state/match and state/hist strings (measured max hist ~700 KB)


def build(transitional):
    # ---- helpers -------------------------------------------------------------
    def up(n):
        """newData at games/$code from a node n levels below it."""
        return "newData" + ".parent()" * n

    def owner_new(n):
        # meta/owner is create-once and immutable, so the post-write value is the owner.
        return f"auth != null && {up(n)}.child('meta/owner').val() === auth.uid"

    G = "root.child('games/' + $code)"
    OWNER_OLD = f"auth != null && {G}.child('meta/owner').val() === auth.uid"
    MEMBER = f"auth != null && {G}.child('members/' + auth.uid).exists()"
    PLAYER = f"auth != null && {G}.child('members/' + auth.uid + '/role').val() === 'player'"

    def v2(n, expr):
        """Validation for a v2 node n levels below games/$code. In the transitional rules
        it only applies when the game is a v2 game (has meta after the write)."""
        if not transitional:
            return expr
        return f"!{up(n)}.child('meta').exists() || ({expr})"

    def other(n):
        return {".validate": v2(n, "false")}

    def s(maxlen, n, extra=""):
        e = f"newData.isString() && newData.val().length <= {maxlen}" + (f" && {extra}" if extra else "")
        return {".validate": v2(n, e)}

    def now(n):
        return {".validate": v2(n, "newData.val() === now")}

    def boolean(n):
        return {".validate": v2(n, "newData.isBoolean()")}

    def intin(n, lo, hi):
        return {".validate": v2(n, f"newData.isNumber() && newData.val() >= {lo} && newData.val() <= {hi} && newData.val() % 1 === 0")}

    def number(n):
        return {".validate": v2(n, "newData.isNumber()")}

    def darts(n):  # list of up to 3 darts {n, m}
        return {
            ".validate": v2(n, "!newData.child('3').exists()"),
            "$d": {
                ".validate": v2(n + 1, f"$d.matches(/^[0-2]$/) && newData.hasChildren(['n','m'])"),
                "n": intin(n + 2, 0, 25), "m": intin(n + 2, 0, 3), "$other": other(n + 2)},
        }

    # ---- games/$code -----------------------------------------------------------
    code = {
        ".validate": f"$code.matches({CODE_RE})",
        # Delete-only, owner-only. newData exists for every non-delete write, so this
        # never grants (and never cascades to) any other write.
        ".write": f"auth != null && !newData.exists() && data.child('meta/owner').val() === auth.uid",

        "meta": {
            ".read": "auth != null",
            # create-once, only on a brand-new code (the game node did not exist before)
            ".write": "auth != null && !data.exists() && !data.parent().exists() && newData.child('owner').val() === auth.uid",
            ".validate": v2(1, "newData.hasChildren(['v','owner','created'])"),
            "v": {".validate": v2(2, "newData.val() === 2")},
            "owner": {".validate": v2(2, "newData.isString() && newData.val() === auth.uid")},
            "created": now(2),
            "$other": other(2),
        },

        "lobby": {
            ".read": "auth != null",
            ".write": owner_new(1),
            ".validate": v2(1, "newData.hasChildren(['names','joinOpen','ended'])"),
            "names": {"$i": {".validate": v2(3, f"$i.matches({SIDE_RE}) && newData.isString() && newData.val().length <= 20")}},
            "open": {"$i": {".validate": v2(3, f"$i.matches({SIDE_RE}) && newData.isBoolean()")}},
            "joinOpen": boolean(2), "ended": boolean(2),
            "game": s(24, 2),
            "$other": other(2),
        },

        "secret": {
            # Only the owner (to re-show the invitations, e.g. after a host takeover).
            # The rules engine reads it to check invitation keys; no other client can.
            ".read": OWNER_OLD,
            ".write": owner_new(1),
            ".validate": v2(1, "newData.hasChildren(['playerKey','spectatorKey'])"),
            "playerKey": {".validate": v2(2, f"newData.isString() && newData.val().matches({KEY_RE})")},
            "spectatorKey": {".validate": v2(2, f"newData.isString() && newData.val().matches({KEY_RE})")},
            "$other": other(2),
        },

        # Invitation proof, written by the joiner in the same update as members/$uid.
        # Nobody can read it (not the owner, not the joiner), so keys never appear in
        # member records or anywhere a client can read them back.
        "joins": {
            "$uid": {
                ".read": False,
                ".write": "auth != null && auth.uid === $uid",
                ".validate": v2(2, "newData.hasChildren(['k','role','t'])"),
                "k": {".validate": v2(3, f"newData.isString() && newData.val().matches({KEY_RE})")},
                "role": s(10, 3, "(newData.val() === 'player' || newData.val() === 'spectator')"),
                "t": now(3), "$other": other(3),
            },
        },

        "requests": {
            ".read": OWNER_OLD,
            "$uid": {
                ".read": "auth != null && auth.uid === $uid",
                ".write": (
                    f"(auth != null && auth.uid === $uid && !data.exists() && newData.exists()"
                    f" && {G}.child('lobby/joinOpen').val() === true"
                    f" && !{G}.child('blocked/' + auth.uid).exists()"
                    f" && !{G}.child('members/' + auth.uid).exists())"
                    f" || (!newData.exists() && (({owner_new(2)}) || (auth != null && auth.uid === $uid)))"),
                ".validate": v2(2, "newData.hasChildren(['name','role','t'])"),
                "name": s(20, 3), "role": s(10, 3, "(newData.val() === 'player' || newData.val() === 'spectator')"),
                "t": now(3), "$other": other(3),
            },
        },

        "members": {
            ".read": f"({MEMBER}) || ({OWNER_OLD})",
            "$uid": {
                ".write": (
                    f"({owner_new(2)})"
                    # invitation self-join: player link -> player, spectator link -> spectator (read-only)
                    f" || (auth != null && auth.uid === $uid && !data.exists() && newData.exists()"
                    f" && {G}.child('lobby/joinOpen').val() === true"
                    f" && !{G}.child('blocked/' + auth.uid).exists()"
                    f" && ((newData.child('role').val() === 'player'"
                    f" && {up(2)}.child('joins/' + $uid + '/k').val() === {G}.child('secret/playerKey').val())"
                    f" || (newData.child('role').val() === 'spectator'"
                    f" && {up(2)}.child('joins/' + $uid + '/k').val() === {G}.child('secret/spectatorKey').val())))"
                    # leaving
                    f" || (auth != null && auth.uid === $uid && !newData.exists())"),
                ".validate": v2(2, "newData.hasChildren(['role','name'])"),
                "role": s(10, 3, "(newData.val() === 'player' || newData.val() === 'spectator')"),
                "name": s(20, 3),
                "$other": other(3),          # no key or any other field can be stored on a member
            },
        },

        "blocked": {
            ".read": OWNER_OLD,
            "$uid": {".write": owner_new(2), ".validate": v2(2, "newData.val() === true")},
        },

        "claims": {
            ".read": f"({MEMBER}) || ({OWNER_OLD})",
            "$i": {
                ".write": (
                    f"({owner_new(2)})"
                    f" || (!data.exists() && newData.exists() && ({PLAYER}) && newData.child('uid').val() === auth.uid)"
                    f" || (auth != null && data.child('uid').val() === auth.uid && newData.child('uid').val() === auth.uid)"
                    f" || (auth != null && !newData.exists() && data.child('uid').val() === auth.uid)"),
                ".validate": v2(2,
                    f"$i.matches({SIDE_RE}) && newData.hasChildren(['uid','dev'])"
                    f" && {up(2)}.child('members/' + newData.child('uid').val() + '/role').val() === 'player'"),
                "uid": s(128, 3), "dev": s(16, 3),
                # optional profile link for stats: the claimer's own account or one of its guests
                "pid": s(200, 3, "(newData.val() === 'u:' + newData.parent().child('uid').val()"
                                 " || newData.val().beginsWith('g:' + newData.parent().child('uid').val() + ':'))"),
                "pname": s(20, 3),
                "$other": other(3),
            },
        },

        "presence": {
            ".read": f"({MEMBER}) || ({OWNER_OLD})",
            "host": {
                ".write": owner_new(2),
                ".validate": v2(2, "newData.hasChildren(['dev','t'])"),
                "dev": s(16, 3), "t": now(3), "$other": other(3),
            },
            # Player presence, per device: presence/p/{uid}/{dev}. Each seated player's device (the owner's too) marks
            # itself "on" (refreshed every 20 s), "away" (left the game screen on purpose) or "lost" (set by the server
            # when its connection drops; only st changes, so t stays the last time the device was seen). Own uid only, players only; anyone may delete its own entries.
            # Per device, so a second device of the same account never looks "lost" for the device holding the seat.
            "p": {
                "$uid": {
                    "$dev": {
                        ".write": f"auth != null && auth.uid === $uid && (!newData.exists() || {G}.child('members/' + auth.uid + '/role').val() === 'player')",
                        ".validate": v2(4, f"$dev.matches({DEV_RE}) && newData.hasChildren(['st','t'])"),
                        "st": s(4, 5, "(newData.val() === 'on' || newData.val() === 'away' || newData.val() === 'lost')"),
                        "t": now(5),
                        # hb: true = this device refreshes its "on" every 20 s (only then can a silent "on" count as lost)
                        "hb": {".validate": v2(5, "newData.val() === true")},
                        "$other": other(5),
                    },
                },
            },
            "$other": other(2),
        },

        "state": {
            ".read": f"({MEMBER}) || ({OWNER_OLD})",
            ".write": owner_new(1),
            ".validate": v2(1,
                "newData.hasChildren(['match','rev','by','cur','phase','updated'])"
                " && newData.child('rev').val() === (data.exists() ? data.child('rev').val() + 1 : 1)"),
            "match": s(CAP_MATCH, 2),
            "rev": {".validate": v2(2, "newData.isNumber() && newData.val() % 1 === 0 && newData.val() >= 1")},
            "by": {".validate": v2(2, "newData.val() === auth.uid")},
            "cur": intin(2, 0, 7),
            "phase": s(4, 2, "(newData.val() === 'play' || newData.val() === 'over')"),
            "updated": now(2),
            # Phase 4B: which archived turn-log blocks this state is built on (match id, block count, hash chain)
            "arc": {
                ".validate": v2(2, "newData.hasChildren(['m','n','h'])"),
                "m": s(40, 3, f"newData.val().matches({ID_RE})"),
                "n": intin(3, 0, ARC_MAX),
                "h": s(24, 3),
                "$other": other(3),
            },
            "$other": other(2),
        },

        # Phase 4B: completed turn-log blocks, written once by the scoreboard, read by everyone in the game
        "arc": {
            ".read": f"({MEMBER}) || ({OWNER_OLD})",
            "$mid": {
                "$i": {
                    ".write": owner_new(3),
                    ".validate": v2(3, f"$mid.matches({ID_RE}) && $i.matches(/^[0-9]{{1,5}}$/) && newData.isString() && newData.val().length <= {CAP_BLOCK}"),
                },
            },
        },

        "undo": {
            ".read": OWNER_OLD,
            "$rev": {".write": owner_new(2), ".validate": v2(2, f"$rev.matches({REV_RE}) && newData.isString() && newData.val().length <= {CAP_DIFF}")},
        },

        "prompts": {
            ".read": OWNER_OLD,
            "$k": {
                ".read": f"auth != null && {G}.child('claims/' + $k + '/uid').val() === auth.uid",
                ".write": owner_new(2),
                ".validate": v2(2, "($k.matches(/^[0-7]$/) || $k === 'h') && newData.isString() && newData.val().length <= 4000"),
            },
        },

        "intents": {
            ".read": OWNER_OLD,
            "$id": {
                ".write": (
                    f"(!data.exists() && newData.exists() && ({PLAYER}) && newData.child('uid').val() === auth.uid"
                    f" && {G}.child('claims/' + newData.child('side').val() + '/uid').val() === auth.uid)"
                    f" || (!newData.exists() && (({owner_new(2)}) || (auth != null && data.child('uid').val() === auth.uid)))"),
                ".validate": v2(2, f"$id.matches({ID_RE}) && newData.hasChildren(['uid','side','baseRev','calls','t'])"),
                "uid": s(128, 3), "side": intin(3, 0, 7), "baseRev": intin(3, 0, 999999999),
                "calls": s(CAP_CALLS, 3), "t": now(3), "$other": other(3),
            },
        },

        "results": {
            "$uid": {
                ".read": "auth != null && auth.uid === $uid",
                "$id": {
                    ".write": f"({owner_new(3)}) || (auth != null && auth.uid === $uid && !newData.exists())",
                    ".validate": v2(3, f"$id.matches({ID_RE}) && newData.hasChildren(['ok','rev'])"),
                    # Phase 5: a move is accepted only while its request still exists, so a move the player
                    # cancelled (deleted) can never be applied afterwards
                    "ok": {".validate": v2(4, "newData.isBoolean() && (newData.val() === false || $id === 'join' || root.child('games/' + $code + '/intents/' + $id).exists())")},
                    "reason": s(80, 4), "rev": intin(4, 0, 999999999), "$other": other(4),
                },
            },
        },

        "live": {
            ".read": f"({MEMBER}) || ({OWNER_OLD})",
            "$side": {
                ".write": f"({owner_new(2)}) || (auth != null && {G}.child('claims/' + $side + '/uid').val() === auth.uid)",
                ".validate": v2(2, f"$side.matches({SIDE_RE}) && newData.hasChildren(['t'])"),
                "darts": darts(3), "t": now(3), "$other": other(3),
            },
        },

        "session": {
            ".read": f"({MEMBER}) || ({OWNER_OLD})",
            "host": {".write": f"({owner_new(2)}) && !data.exists()", ".validate": v2(2, "newData.val() === auth.uid")},
            "ended": {".write": f"({owner_new(2)}) && !data.exists()", ".validate": v2(2, "newData.isNumber()")},
            "games": {"$id": {".write": owner_new(3), ".validate": v2(3, f"$id.matches({ID_RE}) && newData.isString() && newData.val().length <= {CAP_REC}")}},
            "sent": {"$flag": {
                ".write": f"({MEMBER}) && !data.exists() && ($flag === 'u_' + auth.uid || $flag.beginsWith('g_' + auth.uid + '_'))",
                ".validate": v2(3, "newData.val() === true")}},
            "$other": other(2),
        },

        # A player's claim of a forfeit win when the SCOREBOARD's owner is gone (only the scoreboard writes the score,
        # so it applies the claim, in the same update as the state it writes, when it comes back). Allowed only:
        # - for the current match (mid = state/arc/m) while it is being played, in a 2-side game (lobby names 0 and 1 only);
        # - by a player holding one side while the owner holds the other (claims/(1-side));
        # - when the owner's device holding that seat says so: why "away" = its presence is "away";
        #   why "disconnect" = its presence is "lost", or "on" from a refreshing device (hb) but not refreshed, and its last-seen time t is at
        #   least 2 minutes old (server time). A connected device refreshes t every 20 s (an airplane-mode phone
        #   keeps its connection "open" for minutes, so "on" alone doesn't prove it is there).
        # Create-once; only the owner removes it.
        "ffclaim": {
            ".read": f"({MEMBER}) || ({OWNER_OLD})",
            ".write": (
                f"(({owner_new(1)}) && !newData.exists())"
                f" || (auth != null && !data.exists() && newData.child('uid').val() === auth.uid"
                f" && {G}.child('members/' + auth.uid + '/role').val() === 'player'"
                f" && root.child('games/' + $code).child('meta/owner').val() !== auth.uid"
                f" && newData.child('mid').val() === {G}.child('state/arc/m').val()"
                f" && {G}.child('state/phase').val() === 'play'"
                f" && {G}.child('lobby/names/1').exists() && !{G}.child('lobby/names/2').exists()"
                f" && (newData.child('side').val() === 0 || newData.child('side').val() === 1)"
                f" && {G}.child('claims/' + newData.child('side').val() + '/uid').val() === auth.uid"
                f" && {G}.child('claims/' + (1 - newData.child('side').val()) + '/uid').val() === root.child('games/' + $code).child('meta/owner').val()"
                f" && ((newData.child('why').val() === 'away'"
                f" && {G}.child('presence/p/' + root.child('games/' + $code).child('meta/owner').val() + '/' + {G}.child('claims/' + (1 - newData.child('side').val()) + '/dev').val() + '/st').val() === 'away')"
                f" || (newData.child('why').val() === 'disconnect'"
                f" && ({G}.child('presence/p/' + root.child('games/' + $code).child('meta/owner').val() + '/' + {G}.child('claims/' + (1 - newData.child('side').val()) + '/dev').val() + '/st').val() === 'lost' || ({G}.child('presence/p/' + root.child('games/' + $code).child('meta/owner').val() + '/' + {G}.child('claims/' + (1 - newData.child('side').val()) + '/dev').val() + '/st').val() === 'on' && {G}.child('presence/p/' + root.child('games/' + $code).child('meta/owner').val() + '/' + {G}.child('claims/' + (1 - newData.child('side').val()) + '/dev').val() + '/hb').val() === true))"
                f" && now - {G}.child('presence/p/' + root.child('games/' + $code).child('meta/owner').val() + '/' + {G}.child('claims/' + (1 - newData.child('side').val()) + '/dev').val() + '/t').val() >= 120000)))"),
            ".validate": v2(1, "newData.hasChildren(['uid','side','mid','why','t'])"),
            "uid": s(128, 2),
            "side": intin(2, 0, 1),
            "mid": s(40, 2, f"newData.val().matches({ID_RE})"),
            "why": s(10, 2, "(newData.val() === 'away' || newData.val() === 'disconnect')"),
            "t": now(2),
            "$other": other(2),
        },

        "$other": other(1),
    }

    if transitional:
        # Legacy games (no meta before AND after the write) behave exactly as today.
        LEG = "auth != null && !data.child('meta').exists() && !newData.child('meta').exists()"
        code[".read"] = "auth != null && !data.child('meta').exists()"
        code[".write"] = f"({code['.write']}) || ({LEG})"
        # legacy-only child used by the old camera link
        code["cam"] = {".validate": "!newData.parent().child('meta').exists()"}
        # legacy shapes that differ from v2 (state.hist/by-device, claims as device strings)
        code["state"]["hist"] = {".validate": f"!newData.parent().parent().child('meta').exists() && newData.isString() && newData.val().length <= {CAP_LEGACY}"}
        code["state"]["match"] = {".validate": f"{up(2)}.child('meta').exists() ? (newData.isString() && newData.val().length <= {CAP_MATCH}) : (newData.isString() && newData.val().length <= {CAP_LEGACY})"}

    cams = {
        "$code": {
            ".validate": f"$code.matches({CODE_RE}) && newData.hasChildren(['owner','created'])"
                         " && newData.child('owner').val() === (data.exists() ? data.child('owner').val() : auth.uid)",
            ".read": "auth != null && data.child('owner').val() === auth.uid",
            ".write": "auth != null && (data.exists() ? data.child('owner').val() === auth.uid"
                      " : newData.child('owner').val() === auth.uid)",
            "owner": {".validate": "newData.isString()"},
            "created": {".validate": "data.exists() ? newData.val() === data.val() : newData.val() === now"},
            "info": {"name": {".validate": "newData.isString() && newData.val().length <= 40"},
                     "line": {".validate": "newData.isString() && newData.val().length <= 80"},
                     "$other": {".validate": False}},
            "visit": {"seq": {".validate": "newData.isNumber()"}, "turn": {".validate": "newData.isNumber()"},
                      "darts": _plain_darts(), "t": {".validate": "newData.val() === now"}, "$other": {".validate": False}},
            "turns": {"$id": {".validate": f"$id.matches({ID_RE})",
                              "seq": {".validate": "newData.isNumber()"}, "turn": {".validate": "newData.isNumber()"},
                              "darts": _plain_darts(), "t": {".validate": "newData.val() === now"}, "$other": {".validate": False}}},
            "$other": {".validate": False},
        }
    }

    users = {
        "$uid": {
            ".read": "auth != null && auth.uid === $uid",
            ".write": "auth != null && auth.uid === $uid",
            # Light shape checks only (existing data is never re-validated; unknown
            # older fields are allowed so no existing account can be locked out).
            "name": {".validate": "newData.isString() && newData.val().length <= 40"},
            "guests": {"$gid": {
                ".validate": f"$gid.matches({ID_RE})",
                "name": {".validate": "newData.isString() && newData.val().length <= 40"},
                "email": {".validate": "newData.isString() && newData.val().length <= 254"}}},
            "history": {"$sid": {".validate": "newData.hasChildren(['date'])"}},
        }
    }

    return {"rules": {".read": False, ".write": False, "games": {"$code": code}, "cams": cams, "users": users}}


def _plain_darts():
    return {".validate": "!newData.child('3').exists()",
            "$d": {".validate": "$d.matches(/^[0-2]$/)",
                   "n": {".validate": "newData.isNumber() && newData.val() >= 0 && newData.val() <= 25"},
                   "m": {".validate": "newData.isNumber() && newData.val() >= 0 && newData.val() <= 3"},
                   "$other": {".validate": False}}}


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    for name, t in (("final", False), ("transitional", True)):
        p = os.path.join(here, f"database.rules.{name}.json")
        with open(p, "w") as f:
            json.dump(build(t), f, indent=2)
            f.write("\n")
        print("wrote", p)
