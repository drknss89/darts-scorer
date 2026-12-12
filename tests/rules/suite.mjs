// Security Hardening V1: Realtime Database rules acceptance suite (design §M, S1–S12).
// Runs against the RTDB emulator only (project ids start with "demo-", which can never
// reach a real Firebase project).
import { test, describe, before, after, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { initializeTestEnvironment, assertFails, assertSucceeds } from "@firebase/rules-unit-testing";

export const TS = { ".sv": "timestamp" };
const HOST = process.env.RTDB_HOST || "127.0.0.1", PORT = +(process.env.RTDB_PORT || 9000);

export function rulesSuite(name, rulesFile, projectId, extra) {
  describe(`rules: ${name}`, () => {
    let env;
    const as = uid => env.authenticatedContext(uid).database();
    const anon = () => env.unauthenticatedContext().database();
    const C = "QRST", CAM = "WXYZ";
    const PK = "ABCDEFGHJKMNPQRSTUVWXYZ2", SK = "23456789ABCDEFGHJKMNPQRS", PK2 = "ZYXWVUTSRQPNMKJHGFEDCBA9";

    before(async () => {
      env = await initializeTestEnvironment({ projectId, database: { rules: readFileSync(rulesFile, "utf8"), host: HOST, port: PORT } });
    });
    after(async () => { await env.cleanup(); });

    // A v2 game created through the rules (positive test of the creation path):
    // owner "own" plays side 0, player "ply" side 1, spectator "spc"; "out" is an outsider.
    async function createGame(code = C) {
      await assertSucceeds(as("own").ref(`games/${code}`).update({
        meta: { v: 2, owner: "own", created: TS },
        lobby: { names: { 0: "Own", 1: "Ply" }, open: { 0: false, 1: true }, joinOpen: true, ended: false, game: "501" },
        secret: { playerKey: PK, spectatorKey: SK },
        "members/own": { role: "player", name: "Own" },
        "claims/0": { uid: "own", dev: "devown" },
        state: { match: '{"cur":0}', rev: 1, by: "own", cur: 0, phase: "play", updated: TS },
        "session/host": "own",
        "presence/host": { dev: "devown", t: TS },
      }));
      await assertSucceeds(as("own").ref(`games/${code}/members`).update({
        ply: { role: "player", name: "Ply" }, ply2: { role: "player", name: "Ply2" }, spc: { role: "spectator", name: "Spc" } }));
      await assertSucceeds(as("ply").ref(`games/${code}/claims/1`).set({ uid: "ply", dev: "devply" }));
    }
    beforeEach(async () => { await env.clearDatabase(); await createGame(); });

    const g = (p = "") => `games/${C}${p ? "/" + p : ""}`;
    const read = (db, p) => db.ref(p).get();

    test("positive: owner created game; members, claims, state readable by members", async () => {
      for (const u of ["own", "ply", "spc"]) await assertSucceeds(read(as(u), g("state")));
      await assertSucceeds(read(as("ply"), g("members")));
      await assertSucceeds(read(as("ply"), g("claims")));
    });

    test("S1 unauthenticated: every read/write denied", async () => {
      const db = anon();
      for (const p of [g(), g("state"), g("lobby"), g("meta"), g("members"), "games", "cams", `cams/${CAM}`, "users", "users/own", "players", "players/x"])
        await assertFails(read(db, p));
      await assertFails(db.ref(g("state")).set({ match: "{}", rev: 2, by: "x", cur: 0, phase: "play", updated: TS }));
      await assertFails(db.ref(g("requests/x")).set({ name: "x", role: "player", t: TS }));
      await assertFails(db.ref(`cams/${CAM}`).set({ owner: "x", created: TS }));
      await assertFails(db.ref("users/own/name").set("x"));
      await assertFails(db.ref("players/x").set({ a: 1 }));
      await assertFails(db.ref("games/ABCD/meta").set({ v: 2, owner: "x", created: TS }));
    });

    test("S2 outsider: lobby/meta by exact code only; everything else denied; may request to join", async () => {
      const db = as("out");
      await assertSucceeds(read(db, g("lobby")));
      await assertSucceeds(read(db, g("meta")));
      for (const p of ["games", g(), g("state"), g("members"), g("claims"), g("secret"), g("undo"), g("intents"), g("session"), g("presence"), g("live"), g("requests"), g("blocked"), g("results/ply")])
        await assertFails(read(db, p));
      await assertFails(db.ref(g("state")).set({ match: "{}", rev: 2, by: "out", cur: 0, phase: "play", updated: TS }));
      await assertFails(db.ref(g("claims/2")).set({ uid: "out", dev: "d" }));
      await assertFails(db.ref(g("members/out")).set({ role: "player", name: "Out" }));
      await assertFails(db.ref(g("meta/owner")).set("out"));
      await assertFails(db.ref(g("lobby/joinOpen")).set(false));
      await assertFails(db.ref(g("secret/playerKey")).set(PK2));
      await assertFails(db.ref(g("undo/1")).set("x"));
      await assertFails(db.ref(g("intents/i1")).set({ uid: "out", side: 1, baseRev: 1, calls: "[]", t: TS }));
      await assertFails(db.ref(g("live/1")).set({ darts: { 0: { n: 20, m: 3 } }, t: TS }));
      await assertFails(db.ref(g("session/ended")).set(1));
      await assertFails(db.ref(g("session/games/m1")).set("{}"));
      await assertFails(db.ref(g("blocked/out")).set(true));
      await assertFails(db.ref(g("presence/host")).set({ dev: "x", t: TS }));
      await assertFails(db.ref(g()).remove());
      await assertSucceeds(db.ref(g("requests/out")).set({ name: "Out", role: "player", t: TS }));
      await assertSucceeds(read(db, g("requests/out")));             // own request only
      await assertFails(db.ref(g("requests/someoneelse")).set({ name: "X", role: "player", t: TS }));
    });

    test("S2b join requests: closed joining, blocked accounts, existing members, owner approve/deny", async () => {
      await assertSucceeds(as("own").ref(g("blocked/bad")).set(true));
      await assertFails(as("bad").ref(g("requests/bad")).set({ name: "Bad", role: "player", t: TS }));
      await assertFails(as("ply").ref(g("requests/ply")).set({ name: "Ply", role: "player", t: TS }));    // already a member
      await assertSucceeds(as("req").ref(g("requests/req")).set({ name: "Req", role: "spectator", t: TS }));
      await assertSucceeds(read(as("own"), g("requests")));
      await assertSucceeds(as("own").ref(g()).update({ "members/req": { role: "spectator", name: "Req" }, "requests/req": null }));  // approve
      await assertSucceeds(read(as("req"), g("state")));
      await assertSucceeds(as("own").ref(g("lobby/joinOpen")).set(false));
      await assertFails(as("late").ref(g("requests/late")).set({ name: "Late", role: "player", t: TS }));
      await assertFails(as("late2").ref(g("requests/late2")).set({ name: "L", role: "admin", t: TS }));
    });

    test("S3 spectator: reads state, cannot write anything game-changing", async () => {
      const db = as("spc");
      await assertSucceeds(read(db, g("state")));
      await assertFails(db.ref(g("state")).set({ match: "{}", rev: 2, by: "spc", cur: 0, phase: "play", updated: TS }));
      await assertFails(db.ref(g("claims/2")).set({ uid: "spc", dev: "d" }));
      await assertFails(db.ref(g("intents/i1")).set({ uid: "spc", side: 1, baseRev: 1, calls: "[]", t: TS }));
      await assertFails(db.ref(g("undo/2")).set("x"));
      await assertFails(db.ref(g("live/0")).set({ darts: {}, t: TS }));
      await assertFails(db.ref(g("members/spc/role")).set("player"));
      await assertSucceeds(db.ref(g("members/spc")).remove());       // may leave
    });

    test("S4 malicious player: no state/undo/meta/secret/membership/session writes; own side only", async () => {
      const db = as("ply");
      await assertFails(db.ref(g("state")).set({ match: "{}", rev: 2, by: "ply", cur: 1, phase: "play", updated: TS }));
      await assertFails(db.ref(g("undo/2")).set("x"));
      await assertFails(read(db, g("undo")));
      await assertFails(db.ref(g("meta")).set({ v: 2, owner: "ply", created: TS }));
      await assertFails(read(db, g("secret")));
      await assertFails(db.ref(g("secret/playerKey")).set(PK2));
      await assertFails(db.ref(g("members/out")).set({ role: "player", name: "Out" }));
      await assertFails(db.ref(g("members/spc")).remove());
      await assertFails(db.ref(g("members/ply/role")).set("spectator"));
      await assertFails(db.ref(g("blocked/spc")).set(true));
      await assertFails(db.ref(g("session/ended")).set(1));
      await assertFails(db.ref(g("session/games/m1")).set("{}"));
      await assertFails(db.ref(g("presence/host")).set({ dev: "x", t: TS }));
      await assertFails(db.ref(g("claims/0")).remove());               // someone else's claim
      await assertFails(db.ref(g("claims/0")).set({ uid: "ply", dev: "d" }));
      await assertFails(db.ref(g("intents/i0")).set({ uid: "ply", side: 0, baseRev: 1, calls: "[]", t: TS }));   // not my side
      await assertFails(db.ref(g("intents/i2")).set({ uid: "own", side: 1, baseRev: 1, calls: "[]", t: TS }));   // forged uid
      await assertSucceeds(db.ref(g("intents/i1")).set({ uid: "ply", side: 1, baseRev: 1, calls: '[{"f":"submitScore","a":[60]}]', t: TS }));
      await assertFails(db.ref(g("intents/i1")).set({ uid: "ply", side: 1, baseRev: 1, calls: "[]", t: TS }));   // no edits
      await assertFails(read(db, g("intents")));
      await assertSucceeds(db.ref(g("live/1")).set({ darts: { 0: { n: 20, m: 3 } }, t: TS }));
      await assertFails(db.ref(g("live/0")).set({ darts: {}, t: TS }));
      await assertFails(read(db, g("results/own")));
      await assertSucceeds(db.ref(g("claims/1")).set({ uid: "ply", dev: "newphone" }));   // same account, new device
      await assertSucceeds(db.ref(g("claims/1")).set({ uid: "ply", dev: "d", pid: "u:ply", pname: "Ply" }));        // own profile link
      await assertSucceeds(db.ref(g("claims/1")).set({ uid: "ply", dev: "d", pid: "g:ply:guest1", pname: "G" }));    // own guest
      await assertFails(db.ref(g("claims/1")).set({ uid: "ply", dev: "d", pid: "u:own", pname: "Own" }));            // someone else's stats
      await assertFails(db.ref(g("claims/1")).set({ uid: "ply", dev: "d", pid: "g:own:guest1", pname: "X" }));
      await assertFails(db.ref(g("claims/1")).set({ uid: "ply", dev: "d", pid: "u:plyX", pname: "X" }));
      await assertSucceeds(db.ref(g("claims/1")).remove());
    });

    const join = (uid, role, k, name = uid) => as(uid).ref(g()).update({
      [`joins/${uid}`]: { k, role, t: TS }, [`members/${uid}`]: { role, name } });

    test("S4b invitations: 24-char player and spectator keys; wrong/rotated/closed/blocked denied", async () => {
      await assertFails(as("inv").ref(g("members/inv")).set({ role: "player", name: "Inv" }));          // no proof
      await assertFails(join("inv", "player", PK2));                                                     // wrong key
      await assertFails(join("inv", "player", SK));                                                      // spectator key can't make a player
      await assertFails(join("inv", "spectator", PK));                                                   // player key can't make a spectator either
      await assertFails(as("inv").ref(g()).update({ "joins/inv": { k: PK, role: "player", t: TS }, "members/inv": { role: "player", name: "Inv", k: PK } }));  // key on member record
      await assertSucceeds(join("inv", "player", PK));
      await assertSucceeds(as("inv").ref(g("claims/2")).set({ uid: "inv", dev: "d" }));
      await assertSucceeds(join("watcher", "spectator", SK));
      await assertSucceeds(read(as("watcher"), g("state")));
      await assertFails(as("watcher").ref(g("claims/3")).set({ uid: "watcher", dev: "d" }));            // read-only
      await assertFails(as("watcher").ref(g("intents/w1")).set({ uid: "watcher", side: 3, baseRev: 1, calls: "[]", t: TS }));
      await assertSucceeds(as("own").ref(g("secret")).set({ playerKey: PK2, spectatorKey: SK }));         // rotate player link
      await assertSucceeds(read(as("own"), g("secret")));
      await assertFails(join("inv2", "player", PK));
      await assertSucceeds(join("inv2", "player", PK2));
      await assertSucceeds(as("own").ref(g("lobby/joinOpen")).set(false));
      await assertFails(join("inv3", "player", PK2));
      await assertFails(join("inv3b", "spectator", SK));
      await assertSucceeds(as("own").ref(g()).update({ "blocked/inv4": true, "lobby/joinOpen": true }));
      await assertFails(join("inv4", "player", PK2));
    });

    test("S4c invitation keys are never readable back (joins, member records)", async () => {
      await assertSucceeds(join("inv", "player", PK));
      for (const u of ["own", "inv", "ply", "spc", "out"]) {
        await assertFails(read(as(u), g("joins/inv")));
        await assertFails(read(as(u), g("joins")));
      }
      for (const u of ["ply", "spc", "inv", "out"]) await assertFails(read(as(u), g("secret")));
      let rec; await env.withSecurityRulesDisabled(async c => { rec = (await c.database().ref(g("members/inv")).get()).val(); });
      assert.deepEqual(Object.keys(rec).sort(), ["name", "role"]);                                        // no key stored on the member
      await assertSucceeds(as("inv").ref(g("joins/inv")).remove());                                       // joiner may clean up its proof
    });

    test("S4d removal/revocation: owner removes + blocks; member can't come back by link or request", async () => {
      await assertSucceeds(join("inv", "player", PK));
      await assertSucceeds(as("inv").ref(g("claims/2")).set({ uid: "inv", dev: "d" }));
      await assertSucceeds(as("own").ref(g()).update({ "members/inv": null, "claims/2": null, "blocked/inv": true }));
      await assertFails(read(as("inv"), g("state")));
      await assertFails(as("inv").ref(g("claims/2")).set({ uid: "inv", dev: "d" }));
      await assertFails(join("inv", "player", PK));
      await assertFails(as("inv").ref(g("requests/inv")).set({ name: "Inv", role: "player", t: TS }));
      await assertSucceeds(as("own").ref(g("blocked/inv")).remove());                                    // unblock
      await assertSucceeds(join("inv", "player", PK));
    });

    test("S4e join answers: only the host writes, only the requester reads", async () => {
      await assertSucceeds(as("req").ref(g("requests/req")).set({ name: "Req", role: "player", t: TS }));
      await assertSucceeds(as("own").ref(g()).update({ "members/req": { role: "player", name: "Req" }, "requests/req": null, "results/req/join": { ok: true, rev: 0 } }));
      await assertSucceeds(read(as("req"), g("results/req/join")));
      await assertFails(read(as("ply"), g("results/req/join")));
      await assertFails(as("ply").ref(g("results/req/join")).set({ ok: false, rev: 0 }));
      await assertFails(as("req").ref(g("results/req/join")).set({ ok: true, rev: 0 }));
      await assertSucceeds(as("req").ref(g("results/req/join")).remove());
    });

    test("S4f open questions (prompts): owner writes; only that seat's holder (and the owner) reads", async () => {
      const q = JSON.stringify({ id: "m1", ddAsk: { li: 3, min: 0, max: 3 } });
      await assertSucceeds(as("own").ref(g("prompts/1")).set(q));
      await assertSucceeds(as("own").ref(g("prompts/h")).set(q));
      await assertSucceeds(read(as("ply"), g("prompts/1")));                 // holds seat 2 (index 1)
      await assertFails(read(as("ply"), g("prompts/h")));
      await assertFails(read(as("ply"), g("prompts")));
      for (const u of ["spc", "out", "ply2"]) await assertFails(read(as(u), g("prompts/1")));
      await assertFails(as("ply").ref(g("prompts/1")).set(q));
      await assertFails(as("own").ref(g("prompts/9")).set(q));
      await assertFails(as("own").ref(g("prompts/1")).set("x".repeat(4001)));
      await assertSucceeds(read(as("own"), g("prompts")));
      await assertSucceeds(as("own").ref(g("prompts/1")).remove());
    });

    test("S4g archived turn-log blocks (Phase 4B): owner writes, everyone in the game reads, nobody else", async () => {
      const blk = JSON.stringify([{ k: "01", p: 0, v: 45 }]);
      await assertSucceeds(as("own").ref(g("arc/m1/0")).set(blk));
      await assertSucceeds(as("own").ref(g("arc/m1/12")).set(blk));
      for (const u of ["own", "ply", "ply2", "spc"]) await assertSucceeds(read(as(u), g("arc/m1")));
      await assertFails(read(as("out"), g("arc/m1")));
      await assertFails(read(anon(), g("arc/m1/0")));
      for (const u of ["ply", "spc", "out"]) await assertFails(as(u).ref(g("arc/m1/1")).set(blk));
      await assertFails(as("own").ref(g("arc/bad id/0")).set(blk));
      await assertFails(as("own").ref(g("arc/m1/x")).set(blk));
      await assertFails(as("own").ref(g("arc/m1/123456")).set(blk));
      await assertFails(as("own").ref(g("arc/m1/2")).set(5));
      await assertFails(as("own").ref(g("arc/m1/3")).set("x".repeat(64001)));
      await assertSucceeds(as("own").ref(g("arc/m1/3")).set("x".repeat(64000)));
      // state/arc: { m, n, h } only
      const st = (rev, arc) => ({ match: "{}", rev, by: "own", cur: 0, phase: "play", updated: TS, arc });
      const r0 = (await as("own").ref(g("state/rev")).get()).val();
      await assertFails(as("own").ref(g("state")).set(st(r0 + 1, { m: "m1", n: 2 })));
      await assertFails(as("own").ref(g("state")).set(st(r0 + 1, { m: "bad id", n: 2, h: "x" })));
      await assertFails(as("own").ref(g("state")).set(st(r0 + 1, { m: "m1", n: -1, h: "x" })));
      await assertFails(as("own").ref(g("state")).set(st(r0 + 1, { m: "m1", n: 2, h: "x", z: 1 })));
      await assertSucceeds(as("own").ref(g("state")).set(st(r0 + 1, { m: "m1", n: 2, h: "1abc" })));
    });

    test("S4h cancelled moves (Phase 5): a result can accept a move only while its request exists", async () => {
      await assertSucceeds(as("ply").ref(g("intents/c1")).set({ uid: "ply", side: 1, baseRev: 1, calls: "[]", t: TS }));
      await assertSucceeds(as("ply").ref(g("intents/c1")).remove());                       // the player cancels
      await assertFails(as("own").ref(g()).update({ "intents/c1": null, "results/ply/c1": { ok: true, rev: 9 } }));
      await assertSucceeds(as("own").ref(g()).update({ "intents/c1": null, "results/ply/c1": { ok: false, rev: 9, reason: "Cancelled" } }));
      await assertSucceeds(as("ply").ref(g("intents/c2")).set({ uid: "ply", side: 1, baseRev: 1, calls: "[]", t: TS }));
      await assertSucceeds(as("own").ref(g()).update({ "intents/c2": null, "results/ply/c2": { ok: true, rev: 9 } }));
      await assertFails(as("ply").ref(g("intents/c2")).remove());                          // already taken: nothing to cancel
      await assertSucceeds(as("own").ref(g("results/ply/join")).set({ ok: true, rev: 0 }));   // join answers are not moves
    });

    test("S5 claim race: 100 trials, exactly one of two concurrent takers wins", async () => {
      let ok = 0;
      for (let t = 0; t < 100; t++) {
        const r = await Promise.allSettled([
          as("ply").ref(g("claims/3")).set({ uid: "ply", dev: "a" }),
          as("ply2").ref(g("claims/3")).set({ uid: "ply2", dev: "b" })]);
        const wins = r.filter(x => x.status === "fulfilled").length;
        if (wins === 1) ok++;
        await env.withSecurityRulesDisabled(c => c.database().ref(g("claims/3")).remove());
      }
      assert.equal(ok, 100);
    });

    test("S6 ownership immutable (even for the owner)", async () => {
      await assertFails(as("own").ref(g("meta/owner")).set("ply"));
      await assertFails(as("own").ref(g("meta")).remove());
      await assertFails(as("own").ref(g("meta/v")).set(3));
      await assertFails(as("own").ref(g("meta")).set({ v: 2, owner: "own", created: TS }));
      await assertFails(as("out").ref(g("meta")).set({ v: 2, owner: "out", created: TS }));
    });

    test("S7 bulk delete denied; only the owner deletes the whole game", async () => {
      await assertFails(as("out").ref("games").remove());
      await assertFails(as("own").ref("games").remove());
      await assertFails(as("ply").ref(g()).remove());
      await assertFails(as("ply").ref(g()).update({ meta: null, lobby: null, state: null, members: null, claims: null, session: null, secret: null }));
      await assertFails(as("out").ref(g()).set({ meta: { v: 2, owner: "out", created: TS } }));
      await assertSucceeds(as("own").ref(g()).remove());
      let left; await env.withSecurityRulesDisabled(async c => { left = (await c.database().ref(g()).get()).val(); });
      assert.equal(left, null);                            // really gone (checked without rules)
      // final: denied. transitional: an empty code is a "legacy" path, readable as today but empty.
      const after = await read(as("own-fresh-device"), g("state")).then(x => x.val(), () => "denied");
      assert.ok(after === null || after === "denied", String(after));
    });

    test("S8 camera: same account only", async () => {
      await assertSucceeds(as("own").ref(`cams/${CAM}`).set({ owner: "own", created: TS }));
      await assertFails(read(as("out"), `cams/${CAM}`));
      await assertFails(read(as("out"), `cams/${CAM}/visit`));
      await assertFails(as("out").ref(`cams/${CAM}/visit`).set({ seq: 1, turn: 1, darts: { 0: { n: 20, m: 3 } }, t: TS }));
      await assertFails(as("out").ref(`cams/${CAM}/turns`).push({ seq: 1, turn: 1, darts: { 0: { n: 19, m: 1 } }, t: TS }));
      await assertFails(as("out").ref(`cams/${CAM}`).set({ owner: "out", created: TS }));
      await assertFails(as("out").ref(`cams/${CAM}`).remove());
      await assertFails(as("own").ref(`cams/${CAM}/owner`).set("out"));
      await assertSucceeds(as("own").ref(`cams/${CAM}/info`).set({ name: "Own", line: "501 left" }));
      await assertSucceeds(as("own").ref(`cams/${CAM}/visit`).set({ seq: 1, turn: 1, darts: { 0: { n: 20, m: 3 }, 1: { n: 20, m: 3 } }, t: TS }));
      await assertSucceeds(as("own").ref(`cams/${CAM}/turns`).push({ seq: 1, turn: 1, darts: { 0: { n: 20, m: 3 } }, t: TS }));
      await assertFails(as("own").ref(`cams/${CAM}/turns`).push({ seq: 1, turn: 1, darts: { 0: { n: 20, m: 3 }, 1: { n: 1, m: 1 }, 2: { n: 1, m: 1 }, 3: { n: 1, m: 1 } }, t: TS }));
      await assertSucceeds(read(as("own"), `cams/${CAM}`));
      await assertSucceeds(as("own").ref(`cams/${CAM}`).remove());
    });

    test("S9 malformed and oversize writes denied", async () => {
      const own = as("own");
      await assertFails(as("x").ref("games/ab1O").update({ meta: { v: 2, owner: "x", created: TS } }));     // bad code
      await assertFails(as("x").ref("games/QA12345").update({ meta: { v: 2, owner: "x", created: TS } }));
      await assertFails(own.ref(g("junk")).set({ a: 1 }));
      await assertFails(own.ref(g("state")).set({ match: "{}", rev: 2, by: "own", cur: 0, phase: "play", updated: TS, extra: 1 }));
      await assertFails(own.ref(g("state")).set({ match: "{}", rev: 2, by: "own", cur: 9, phase: "play", updated: TS }));
      await assertFails(own.ref(g("state")).set({ match: "{}", rev: 2, by: "own", cur: 0, phase: "won", updated: TS }));
      await assertFails(own.ref(g("state")).set({ match: "{}", rev: 2, by: "own", cur: 0, phase: "play", updated: 5 }));
      await assertFails(own.ref(g("state")).set({ match: 5, rev: 2, by: "own", cur: 0, phase: "play", updated: TS }));
      await assertFails(as("ply").ref(g("intents/i9")).set({ uid: "ply", side: 9, baseRev: 1, calls: "[]", t: TS }));
      await assertFails(as("ply").ref(g("intents/i8")).set({ uid: "ply", side: 1, baseRev: 1, calls: "x".repeat(2049), t: TS }));
      await assertSucceeds(as("ply").ref(g("intents/i7")).set({ uid: "ply", side: 1, baseRev: 1, calls: "x".repeat(2048), t: TS }));
      await assertFails(own.ref(g("claims/8")).set({ uid: "own", dev: "d" }));
      await assertFails(own.ref(g("claims/2")).set({ uid: "out", dev: "d" }));      // not a player member
      await assertFails(as("req").ref(g("requests/req")).set({ name: "Req", role: "player", t: 5 }));
      await assertFails(own.ref(g("lobby/names/0")).set("x".repeat(21)));
      await assertFails(own.ref(g("secret/playerKey")).set(PK.toLowerCase()));
      await assertFails(own.ref(g("secret/playerKey")).set("ABCDEFGH"));          // 8 chars: too short
      await assertFails(own.ref(g("undo/abc")).set("x"));
      await assertFails(own.ref(g("undo/2")).set("x".repeat(64001)));
      const cap = 400000;
      await assertFails(own.ref(g("state")).set({ match: "x".repeat(cap + 1), rev: 2, by: "own", cur: 0, phase: "play", updated: TS }));
      await assertSucceeds(own.ref(g("state")).set({ match: "x".repeat(cap), rev: 2, by: "own", cur: 0, phase: "play", updated: TS }));
    });

    test("S10 state revisions: +1 only, writer recorded as the owner uid", async () => {
      const own = as("own");
      await assertFails(own.ref(g("state")).set({ match: "{}", rev: 3, by: "own", cur: 0, phase: "play", updated: TS }));
      await assertFails(own.ref(g("state")).set({ match: "{}", rev: 1, by: "own", cur: 0, phase: "play", updated: TS }));
      await assertFails(own.ref(g("state")).set({ match: "{}", rev: 2, by: "ply", cur: 0, phase: "play", updated: TS }));
      await assertSucceeds(own.ref(g("state")).set({ match: "{}", rev: 2, by: "own", cur: 1, phase: "play", updated: TS }));
      // atomic host commit: state + undo diff + consume intent + result, in one update
      await assertSucceeds(as("ply").ref(g("intents/a1")).set({ uid: "ply", side: 1, baseRev: 2, calls: "[]", t: TS }));
      await assertSucceeds(own.ref(g()).update({
        state: { match: '{"n":3}', rev: 3, by: "own", cur: 0, phase: "play", updated: TS },
        "undo/3": '[["set","n",2]]', "intents/a1": null, "results/ply/a1": { ok: true, rev: 3 } }));
      await assertSucceeds(read(as("ply"), g("results/ply/a1")));
      await assertSucceeds(as("ply").ref(g("results/ply/a1")).remove());
      // the same commit attempted by a player is rejected as a whole (atomic)
      await assertSucceeds(as("ply").ref(g("intents/a2")).set({ uid: "ply", side: 1, baseRev: 3, calls: "[]", t: TS }));
      await assertFails(as("ply").ref(g()).update({
        state: { match: "{}", rev: 4, by: "ply", cur: 1, phase: "play", updated: TS }, "intents/a2": null }));
      let rev, pending;
      await env.withSecurityRulesDisabled(async c => {
        rev = (await c.database().ref(g("state/rev")).get()).val();
        pending = (await c.database().ref(g("intents/a2")).get()).exists(); });
      assert.equal(rev, 3); assert.equal(pending, true);   // nothing of the rejected update was applied
    });

    test("S11 users isolation and players retired", async () => {
      await assertSucceeds(as("own").ref("users/own").update({ name: "Own", created: 1 }));
      await assertSucceeds(as("own").ref("users/own/history/s1").set({ date: 1, games: { 0: { title: "501", won: true, place: 1 } }, raws: { 0: { won: true } } }));
      await assertSucceeds(as("own").ref("users/own/guests/g1").set({ name: "Guest", email: "", created: 1 }));
      await assertSucceeds(as("own").ref("users/own/guests/g1/history/s1").set({ date: 1, games: {}, raws: {} }));
      await assertSucceeds(read(as("own"), "users/own"));
      await assertFails(read(as("ply"), "users/own"));
      await assertFails(read(as("ply"), "users/own/history"));
      await assertFails(as("ply").ref("users/own/name").set("x"));
      await assertFails(as("ply").ref("users/own/history/s2").set({ date: 1 }));
      await assertFails(read(as("own"), "users"));
      await assertFails(as("own").ref("users/own/name").set("x".repeat(41)));
      await assertSucceeds(as("own").ref("users/own/history/s1").remove());
      await assertFails(read(as("own"), "players/x"));
      await assertFails(as("own").ref("players/x").set({ name: "x" }));
    });

    test("S12 session/sent flags: own keys only, once; ended/games/host owner only", async () => {
      await assertSucceeds(as("ply").ref(g("session/sent/u_ply")).set(true));
      await assertFails(as("ply").ref(g("session/sent/u_ply")).set(true));
      await assertFails(as("ply").ref(g("session/sent/u_own")).set(true));
      await assertFails(as("ply").ref(g("session/sent/u_pl")).set(true));
      await assertSucceeds(as("ply").ref(g("session/sent/g_ply_guest1")).set(true));
      await assertFails(as("out").ref(g("session/sent/u_out")).set(true));
      await assertSucceeds(as("own").ref(g("session/games/m1")).set('{"title":"501"}'));
      await assertSucceeds(as("own").ref(g("session/ended")).set(Date.now()));
      await assertFails(as("own").ref(g("session/ended")).set(Date.now()));
      await assertFails(as("own").ref(g("session/host")).set("own"));     // set once at creation
    });

    test("creation: another account cannot claim an existing code; a brand-new code is anyone's own game", async () => {
      await assertFails(as("out").ref(g()).update({ "meta": { v: 2, owner: "out", created: TS } }));
      await assertSucceeds(as("out").ref("games/HJKM").update({
        meta: { v: 2, owner: "out", created: TS }, "members/out": { role: "player", name: "Out" },
        lobby: { names: { 0: "Out" }, joinOpen: true, ended: false }, secret: { playerKey: PK2, spectatorKey: SK },
        state: { match: "{}", rev: 1, by: "out", cur: 0, phase: "play", updated: TS } }));
      await assertFails(as("out").ref("games/HJKN").update({ meta: { v: 2, owner: "own", created: TS } }));   // can't create for someone else
    });

    test("host takeover by the same account on another device", async () => {
      await assertSucceeds(as("own").ref(g("presence/host")).set({ dev: "tablet2", t: TS }));
      await assertSucceeds(as("own").ref(g("claims/0")).set({ uid: "own", dev: "tablet2" }));
      await assertSucceeds(read(as("own"), g("undo")));
      await assertSucceeds(read(as("own"), g("intents")));
    });

    test("player presence (per device): own uid only, players only, fixed shape; members read it", async () => {
      const P = (u, d = "dev" + u) => g(`presence/p/${u}/${d}`);
      await assertSucceeds(as("ply").ref(P("ply")).set({ st: "on", t: TS }));
      await assertSucceeds(as("ply").ref(P("ply")).set({ st: "away", t: TS }));
      await assertSucceeds(as("ply").ref(P("ply")).set({ st: "lost", t: TS }));            // what onDisconnect writes
      await assertSucceeds(as("ply").ref(P("ply")).set({ st: "on", t: TS, hb: true }));   // a device that refreshes says so
      await assertFails(as("ply").ref(P("ply")).set({ st: "on", t: TS, hb: false }));      // hb is only ever true
      await assertFails(as("ply").ref(P("ply")).set({ st: "on", t: TS, hb: "yes" }));
      { await as("ply").ref(P("ply", "hb")).set({ st: "on", t: TS, hb: true }); let t0; await env.withSecurityRulesDisabled(async c => { t0 = (await c.database().ref(g("presence/p/ply/hb/t")).get()).val(); });
        await assertSucceeds(as("ply").ref(P("ply", "hb")).update({ st: "lost" }));            // what onDisconnect does: only st changes
        let v; await env.withSecurityRulesDisabled(async c => { v = (await c.database().ref(g("presence/p/ply/hb")).get()).val(); });
        assert.equal(v.st, "lost"); assert.equal(v.t, t0); assert.equal(v.hb, true); }                                  // t stays the last-seen time
      await assertSucceeds(as("ply").ref(P("ply", "phone2")).set({ st: "on", t: TS }));     // a second device of the same account
      await assertSucceeds(as("own").ref(P("own")).set({ st: "on", t: TS }));
      for (const u of ["own", "ply", "spc"]) await assertSucceeds(read(as(u), g("presence/p")));
      await assertFails(read(as("out"), g("presence/p")));
      await assertFails(as("ply").ref(P("own")).set({ st: "on", t: TS }));                 // someone else's entry
      await assertFails(as("own").ref(P("ply")).remove());                                // not even the owner
      await assertFails(as("spc").ref(P("spc")).set({ st: "on", t: TS }));                 // spectators aren't players
      await assertFails(as("out").ref(P("out")).set({ st: "on", t: TS }));                 // outsiders
      await assertFails(as("ply").ref(P("ply")).set({ st: "gone", t: TS }));               // only on / away / lost
      await assertFails(as("ply").ref(P("ply")).set({ st: "on", t: 1 }));                  // server time only
      await assertFails(as("ply").ref(P("ply")).set({ st: "on", t: TS, x: 1 }));           // nothing else stored
      await assertFails(as("ply").ref(P("ply", "x".repeat(17))).set({ st: "on", t: TS }));
      await assertFails(as("ply").ref(g("presence/p/ply")).set("on"));
      await assertSucceeds(as("ply").ref(P("ply")).remove());                              // leaving
    });

    test("forfeit claim against an absent scoreboard owner: adversarial", async () => {
      const claim = (o = {}) => Object.assign({ uid: "ply", side: 1, mid: "m1", why: "away", t: TS }, o);
      const raw = (p, v) => env.withSecurityRulesDisabled(c => c.database().ref(g(p)).set(v));
      const ownP = st => raw("presence/p/own/devown", st);
      const ref = (u = "ply") => as(u).ref(g("ffclaim"));
      await raw("state/arc", { m: "m1", n: 0, h: "h" });
      await assertFails(ref().set(claim()));                                                   // owner has no presence entry
      await ownP({ st: "on", t: Date.now() });
      await assertFails(ref().set(claim()));                                                   // owner here
      await ownP({ st: "away", t: Date.now() });
      await raw("presence/p/own/othertab", { st: "away", t: Date.now() });
      await assertFails(ref().set(claim({ mid: "m0" })));                                      // an older match
      await assertFails(ref().set(claim({ why: "disconnect" })));                              // reason must match: away is not lost
      await assertFails(ref().set(claim({ side: 0 })));                                        // the owner's side
      await assertFails(ref("ply2").set(claim({ uid: "ply2" })));                              // not holding that side
      await assertFails(ref("spc").set(claim({ uid: "spc" })));                                // spectator
      await assertFails(ref().set(claim({ uid: "own" })));                                     // forged uid
      await assertFails(ref("own").set(claim({ uid: "own", side: 0 })));                       // the owner can't claim
      await assertFails(ref().set(claim({ x: 1 })));
      await raw("lobby/names/2", "Third");
      await assertFails(ref().set(claim()));                                                   // 3+ sides
      await raw("lobby/names/2", null);
      await raw("state/phase", "over");
      await assertFails(ref().set(claim()));                                                   // match already over
      await raw("state/phase", "play");
      await ownP({ st: "on", t: Date.now() });
      await raw("presence/p/own/othertab", { st: "lost", t: Date.now() - 999999 });
      await assertFails(ref().set(claim({ why: "disconnect" })));                              // only the device holding the owner's seat counts
      await ownP({ st: "lost", t: Date.now() });
      await assertFails(ref().set(claim({ why: "disconnect" })));                              // lost just now
      await ownP({ st: "on", t: Date.now() - 30000, hb: true });
      await assertFails(ref().set(claim({ why: "disconnect" })));                              // "on", refreshed recently: here
      await ownP({ st: "on", t: Date.now() - 130000 });
      await assertFails(ref().set(claim({ why: "disconnect" })));                              // an older app's "on" (written once, no hb): it may be playing
      await ownP({ st: "on", t: Date.now() - 999999 });
      await assertFails(ref().set(claim({ why: "disconnect" })));                              // …however old
      await ownP({ st: "on", t: Date.now() - 130000, hb: true });
      await assertSucceeds(ref().set(claim({ why: "disconnect" })));                           // "on" from a refreshing device, silent 2+ minutes (airplane mode)
      await env.withSecurityRulesDisabled(c => c.database().ref(g("ffclaim")).remove());
      await ownP({ st: "lost", t: Date.now() - 130000 });
      await assertFails(ref().set(claim({ why: "away" })));                                    // reason must match: lost is not away
      await assertSucceeds(ref().set(claim({ why: "disconnect" })));                           // lost 2+ minutes ago
      await assertFails(ref().set(claim({ why: "disconnect" })));                              // create-once
      await assertFails(ref().remove());
      await assertSucceeds(read(as("spc"), g("ffclaim")));
      await assertFails(read(as("out"), g("ffclaim")));
      // the scoreboard applies it and clears it in the same update as the new state (atomic)
      await assertSucceeds(as("own").ref(g()).update({ ffclaim: null,
        state: { match: '{"cur":0}', arc: { m: "m1", n: 0, h: "h" }, rev: 2, by: "own", cur: 0, phase: "over", updated: TS } }));
      { let v = 1; await env.withSecurityRulesDisabled(async c => { v = (await c.database().ref(g("ffclaim")).get()).val(); }); assert.equal(v, null); }
      await raw("state/phase", "play");
      await ownP({ st: "away", t: Date.now() });
      await assertSucceeds(ref().set(claim()));                                                // stepped away: straight away
    });

    if (extra) extra({ env: () => env, as, anon, read, g, C, TS });
  });
}
