# Trusted rules test suite (proposed location: `.github/rules-tests/` on `main`)

The credential-free `test` job of `trusted-rules-deploy.yml` runs ONLY this suite, against the caller's rules file
as data (`ci/rules_test.sh`). Contents when approved (one reviewed PR to `main`, CODEOWNERS = Ryan):

| File | Source |
|---|---|
| `suite.mjs` | `tests/rules/suite.mjs` at Security V1 `e034d14` (S1–S12), path handling changed to `process.env.RULES_FILE` |
| `run.test.mjs` | new: `rulesSuite(process.env.RULES_CLASS, process.env.RULES_FILE, "demo-darts-trusted", ...)` plus the class-specific checks from `final.test.mjs` / `transitional.test.mjs` (selected by `RULES_CLASS`), plus a marker check: an unauthenticated read of `/_rulesver/<id>` is allowed and of a random id is denied, and no data can be written under `_rulesver` |
| `package.json` | the four devDependencies at the versions on `security-hardening-v1` (rules-unit-testing 5.0.2, firebase 12.19.0, firebase-tools 15.37.0) without axe-core |
| `package-lock.json` | generated once with `npm install --package-lock-only` by Ryan or in a reviewed CI run; **required**, `npm ci` refuses to run without it |

Not yet generated here: this session has no network access for npm, so the lockfile and the ported suite are part
of the implementation step, not of this proposal. The deploy cannot start without them (`npm ci` fails closed).
