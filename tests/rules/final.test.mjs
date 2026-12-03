import { test } from "node:test";
import { assertFails } from "@firebase/rules-unit-testing";
import { rulesSuite } from "./suite.mjs";
const RULES = new URL("../../rules/database.rules.final.json", import.meta.url).pathname;

rulesSuite("final", RULES, "demo-darts-final", ({ env, as, read, TS }) => {
  test("final: legacy (pre-V1) games are no longer readable or writable", async () => {
    await env().withSecurityRulesDisabled(c => c.database().ref("games/HGCY").set({
      state: { match: "{}", hist: "[]", rev: 1, by: "devA", updated: 1 }, claims: { 0: "devA" } }));
    await assertFails(read(as("any"), "games/HGCY"));
    await assertFails(read(as("any"), "games/HGCY/state"));
    await assertFails(as("any").ref("games/HGCY/state").set({ match: "{}", hist: "[]", rev: 2, by: "devB", updated: TS }));
    await assertFails(as("any").ref("games/HGCY").remove());
    await assertFails(as("any").ref("games/HGCY/cam").set({ host: "devA", created: TS }));
  });
});
