import { test } from "node:test";
import { assertFails, assertSucceeds } from "@firebase/rules-unit-testing";
import { rulesSuite } from "./suite.mjs";
const RULES = new URL("../../rules/database.rules.transitional.json", import.meta.url).pathname;

// The full v2 suite must pass unchanged under the transitional rules, plus legacy compatibility.
rulesSuite("transitional", RULES, "demo-darts-transitional", ({ env, as, anon, read, TS }) => {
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
    await assertSucceeds(as("any").ref("games/NEWP/state").set({ match: "{}", hist: "[]", rev: 1, by: "devC", updated: TS }));   // old client hosting
    await assertSucceeds(as("any").ref("games/CAMS/cam").set({ host: "devC", created: TS }));                                   // old camera link
    await assertSucceeds(as("any").ref("games/HGCY").remove());
    await assertFails(read(as("any"), "games"));                                                                                // still no listing
    await assertFails(as("any").ref("games/HGCY/state/hist").set("x".repeat(8000001)));                                        // legacy size bound
  });

  test("transitional: a legacy game cannot be converted or hijacked into a v2 game", async () => {
    await legacy();
    await assertFails(as("out").ref("games/HGCY/meta").set({ v: 2, owner: "out", created: TS }));
    await assertFails(as("out").ref("games/HGCY").update({ meta: { v: 2, owner: "out", created: TS }, "members/out": { role: "player", name: "O" } }));
  });

  test("transitional: v2 games cannot be reached through the legacy branch", async () => {
    // (games/QRST is a v2 game created by the shared suite's beforeEach)
    await assertFails(read(as("out"), "games/QRST"));
    await assertFails(as("out").ref("games/QRST/state").set({ match: "{}", hist: "[]", rev: 2, by: "devX", updated: TS }));
    await assertFails(as("out").ref("games/QRST").remove());
    await assertFails(as("own").ref("games/QRST/state").set({ match: "{}", hist: "[]", rev: 2, by: "own", cur: 0, phase: "play", updated: TS }));  // no hist on v2
    await assertFails(as("out").ref("games/QRST/cam").set({ host: "devX", created: TS }));
  });
});
