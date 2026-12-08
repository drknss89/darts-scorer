// Trusted rules test entry point (.github/rules-tests on main; D7). Run ONLY by .github/ci/rules_test.sh:
//   RULES_FILE=<exact bytes under test> RULES_CLASS=final|transitional  firebase emulators:exec --only database
//   --project demo-darts-trusted "node --test run.test.mjs"
// Emulator only: "demo-" project ids can never reach a real Firebase project.
// The shared S1–S12 suite (suite.mjs) is byte-identical to tests/rules/suite.mjs at security-hardening-v1 e034d14.
// The class-specific checks below are copied from tests/rules/final.test.mjs and tests/rules/transitional.test.mjs
// at the same commit; only the rules file now comes from RULES_FILE. Plus the version-marker checks (_rulesver).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { assertFails, assertSucceeds } from "@firebase/rules-unit-testing";
import { rulesSuite } from "./suite.mjs";

const RULES = process.env.RULES_FILE, CLASS = process.env.RULES_CLASS;
if (!RULES) throw new Error("RULES_FILE is required");
if (CLASS !== "final" && CLASS !== "transitional") throw new Error("RULES_CLASS must be final or transitional, got " + CLASS);
const TREE = JSON.parse(readFileSync(RULES, "utf8"));

// Same canonical form as .github/ci/rules_marker.py (sorted keys, no spaces; marker subtree removed).
function canon(v) {
  if (Array.isArray(v)) return "[" + v.map(canon).join(",") + "]";
  if (v && typeof v === "object") return "{" + Object.keys(v).sort().map(k => JSON.stringify(k) + ":" + canon(v[k])).join(",") + "}";
  return JSON.stringify(v);
}
const MARK = (TREE.rules || {})._rulesver;

rulesSuite(CLASS, RULES, "demo-darts-trusted", ({ env, as, anon, read, TS }) => {
  if (CLASS === "final") {
    test("final: legacy (pre-V1) games are no longer readable or writable", async () => {
      await env().withSecurityRulesDisabled(c => c.database().ref("games/HGCY").set({
        state: { match: "{}", hist: "[]", rev: 1, by: "devA", updated: 1 }, claims: { 0: "devA" } }));
      await assertFails(read(as("any"), "games/HGCY"));
      await assertFails(read(as("any"), "games/HGCY/state"));
      await assertFails(as("any").ref("games/HGCY/state").set({ match: "{}", hist: "[]", rev: 2, by: "devB", updated: TS }));
      await assertFails(as("any").ref("games/HGCY").remove());
      await assertFails(as("any").ref("games/HGCY/cam").set({ host: "devA", created: TS }));
    });
  } else {
    const legacy = () => env().withSecurityRulesDisabled(c => c.database().ref("games/HGCY").set({
      state: { match: "{}", hist: "[]", rev: 1, by: "devA", updated: 1 }, claims: { 0: "devA" }, session: { host: "devA" } }));
    test("transitional: legacy games keep today's behaviour for signed-in users only", async () => {
      await legacy();
      await assertFails(read(anon(), "games/HGCY"));
      await assertFails(anon().ref("games/HGCY/state").set({ match: "{}", hist: "[]", rev: 2, by: "x", updated: TS }));
      await assertSucceeds(read(as("any"), "games/HGCY"));
      await assertSucceeds(as("any").ref("games/HGCY/state").set({ match: '{"a":1}', hist: "[]", rev: 2, by: "devB", updated: TS }));
      await assertSucceeds(as("any").ref("games/HGCY/claims/1").set("devB"));
      await assertSucceeds(as("any").ref("games/HGCY/claims/1").remove());
      await assertSucceeds(as("any").ref("games/HGCY/session/games/m1").set("{}"));
      await assertSucceeds(as("any").ref("games/HGCY/session/sent/u_x").set(true));
      await assertSucceeds(as("any").ref("games/HGCY/session/ended").set(1));
      await assertSucceeds(as("any").ref("games/NEWP/state").set({ match: "{}", hist: "[]", rev: 1, by: "devC", updated: TS }));
      await assertSucceeds(as("any").ref("games/CAMS/cam").set({ host: "devC", created: TS }));
      await assertSucceeds(as("any").ref("games/HGCY").remove());
      await assertFails(read(as("any"), "games"));
      await assertFails(as("any").ref("games/HGCY/state/hist").set("x".repeat(8000001)));
    });
    test("transitional: a legacy game cannot be converted or hijacked into a v2 game", async () => {
      await legacy();
      await assertFails(as("out").ref("games/HGCY/meta").set({ v: 2, owner: "out", created: TS }));
      await assertFails(as("out").ref("games/HGCY").update({ meta: { v: 2, owner: "out", created: TS }, "members/out": { role: "player", name: "O" } }));
    });
    test("transitional: v2 games cannot be reached through the legacy branch", async () => {
      await assertFails(read(as("out"), "games/QRST"));
      await assertFails(as("out").ref("games/QRST/state").set({ match: "{}", hist: "[]", rev: 2, by: "devX", updated: TS }));
      await assertFails(as("out").ref("games/QRST").remove());
      await assertFails(as("own").ref("games/QRST/state").set({ match: "{}", hist: "[]", rev: 2, by: "own", cur: 0, phase: "play", updated: TS }));
      await assertFails(as("out").ref("games/QRST/cam").set({ host: "devX", created: TS }));
    });
  }

  // Version marker (.github/ci/rules_marker.py). Staging rules must carry one (rules_target.py); when present it
  // must be self-consistent, readable without sign-in only at its own id, and never writable.
  test("marker: absent, or exactly one self-consistent, read-only id", async () => {
    if (MARK === undefined) return;   // allowed only where rules_target.py does not require it (SEC)
    const ids = Object.keys(MARK);
    assert.equal(ids.length, 1, "exactly one marker id");
    const id = ids[0];
    assert.deepEqual(MARK[id], { ".read": true });
    const body = JSON.parse(JSON.stringify(TREE)); delete body.rules._rulesver;
    const c = canon(body);
    assert.ok(/^[\x00-\x7f]*$/.test(c), "rules must be ASCII so this canonical form equals rules_marker.py (json.dumps escapes non-ASCII)");
    assert.equal(id, createHash("sha256").update(c).digest("hex").slice(0, 32), "marker id matches the rules");
    await assertSucceeds(read(anon(), `_rulesver/${id}`));
    await assertFails(read(anon(), `_rulesver/${"0".repeat(32)}`));
    await assertFails(read(anon(), "_rulesver"));
    await assertFails(anon().ref(`_rulesver/${id}`).set(true));
    await assertFails(as("own").ref(`_rulesver/${id}`).set(true));
  });
});
