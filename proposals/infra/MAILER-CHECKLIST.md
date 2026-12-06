# Production mailer: investigation checklist for Ryan (read-only)

**Do not send test e-mails, do not call the web-app URL, do not run any function in the script editor, do not change
or redeploy anything.** Everything below only looks.

## What is confirmed and what is not

| | Status | Evidence |
|---|---|---|
| The mailer URL and its shared key are public | **Confirmed** | Both are in `index.html` on `main` (public repository and public site). |
| The client chooses the recipient, subject and HTML body | **Confirmed** | `sendEmail(to, subject, html)` posts `{key, to, subject, html}` to the script. |
| The web app accepts calls from anyone | **Probable** | The app calls it with no sign-in; a "Who has access: Anyone" deployment is needed for that. Check in step 2. |
| The script relies on the key alone (no other server-side checks) | **Unknown** | Only visible in the script source (step 1). |
| Abuse has happened | **Unknown** | Executions log and Gmail (steps 3 and 4). |

If step 1 shows the script checks only the key, the vulnerability is confirmed: anyone can send arbitrary HTML
e-mail from your Gmail to any address, up to the daily quota.

## 1. Script source (script.google.com → My Projects → the Darts mailer project → Editor)
Write down yes/no for each; do not edit:
- [ ] Which function handles the request (`doPost`)? Does it compare the `key` and nothing else?
- [ ] **Authentication:** anything besides the key (e.g. verifying a Firebase ID token, checking the caller's account)?
- [ ] **Recipients:** any allowlist, domain check, or "only the signed-in player's own address"? Any limit on the number of recipients (comma-separated `to`)?
- [ ] **Rate limits:** any per-day or per-recipient cap (e.g. a counter in `PropertiesService`/`CacheService`)?
- [ ] **Message validation:** is the HTML used as-is? Any size limit? Is the subject free text?
- [ ] Sending call used: `MailApp.sendEmail` or `GmailApp.sendEmail`; any `replyTo`/`name`/`bcc` set from the request?
- [ ] Does it log requests anywhere (Logger, a Sheet)?
A screenshot of the code is the most useful thing to share. The key in it is already public; still, crop it out.

## 2. Deployment settings (Editor → Deploy → Manage deployments)
- [ ] The web-app deployment whose URL ends in the ID used by the app (`…AKfycbyh3MbZ…/exec`).
- [ ] "Execute as": expected **Me**. "Who has access": expected **Anyone**.
- [ ] Number of deployments and versions (old deployments may still be live).

## 3. Execution history (Editor → left sidebar → Executions)
- [ ] Filter the last 30 days (or the longest available). Note executions per day and status (Completed/Failed).
- [ ] Compare with when matches were actually played and recaps sent. Look for bursts, night-time runs, or days with no games.
- [ ] Note any failures mentioning quota ("Service invoked too many times for one day: email").

## 4. Gmail (the account the script runs as)
- [ ] Search `in:sent newer_than:60d` and scan for recipients you don't recognise or subjects that are not Darts recaps.
- [ ] Search `from:mailer-daemon newer_than:60d` (bounces): many bounces to unknown addresses suggest abuse.
- [ ] Look for Google warnings about sending limits or suspicious activity in the inbox.
- [ ] https://myaccount.google.com/security → "Recent security activity" and "Your connections to third-party apps & services".

## 5. Report back (on issue #10)
Yes/no answers from step 1, the settings from step 2, counts and anything odd from steps 3–4. No message contents,
no e-mail addresses of other people.

## Containment, by scenario (each needs separate approval; nothing here changes production yet)

**Scenario 1: no evidence of abuse.**
Keep e-mail working. Prepare and review a server-side fix in the script, then deploy it as a new version once approved:
1. Verify the caller: the app sends its Firebase ID token; the script verifies it with Google's public keys and gets the account.
2. Recipients: only that account's own verified e-mail and the e-mails of its saved guests (stored server-side), max N per call.
3. Caps: per account per day, and a global cap well below the Gmail quota.
4. Content: build the HTML from a fixed template on the server, or escape and size-limit what the client sends.
5. Then retire the shared key (it can no longer authorise anything). Rotating the key alone does not help while it ships in the client.

**Scenario 2: evidence of unauthorised e-mail.** Recommended urgently, still needs your approval:
1. First keep evidence: screenshots of Executions and examples from Sent (addresses blurred).
2. Stop the relay: Manage deployments → archive the web-app deployment. Effect: recap e-mails stop failing loudly in the app
   ("send failed"); the app does not fall back to EmailJS automatically. Everything else in the app is unaffected.
3. Check the Google account: password, 2-step verification, recent activity; if Google limited sending, follow its notice.
4. Then the Scenario 1 fix, deployed as a NEW deployment (new URL), with the app updated through the normal approved release.
