# DartFusion — animation evidence inventory and functional supersession audit
**UI-05 / ANIM-01 · Conversation 05 — Animations & Sound · 2026-12-19**

**Status: OWNER-APPROVED DOCUMENTATION-ONLY PUBLICATION.** Direct A&P in conversation 05 on 2026-12-19. No implementation or release authority. Read-only investigation of historical artifacts and source; no application, candidate, branch, workflow, issue, infrastructure or deployment changes. No candidate/harness/browser execution. No acceptance or release gate waived. This is a documentation draft, not a new engine or a release candidate.

## 1. Scope and immutable identities

Repository `drknss89/darts-scorer`, connected account `drknss89`. Documentation baseline observed via identical-ref comparison at `cd3e71f5109c625a7f98a11979799d6417767c48`. Publication preflight confirmed this exact parent and tree; parent is recovery point. CURRENT-STATUS.md blob `655ba735df9c81ccfa913a5dd5ffee2612558dd4`, TESTING-REGISTER.md `e6bfd61a4df22791c1b495d735476911426c2463`, ROADMAP.md `5c28c27fbe5a0e1417e2de613326c2007f3874a1`, CHATGPT-TASKS.md `f1386b439c1e7b2d26476e4452bf32d778c9ac71`, KNOWN-ISSUES.md `6019865ab45e9b6f10c3948e40ed9c9c81339d6c`, BRANCH-REGISTER.md `9b3aafa7ed59d98ac3e4b4cb47ccf2b0c20b93db`. Prior accepted development log remains the authority for G5E7; this does not duplicate or supersede that acceptance.

| Source boundary | Exact Git revision | Engine blob |
|---|---|---|
| main | ddf4f8f25136ffce5a8b5922bf92cb500cdb2766 | a2c71afe5f528db95a3908472d986dbfe9bc65d1 |
| STAGING scoreboard alignment | 1bd6f72c7d6f4d5d6d94593795687ba270602079 | same V1 |
| SECURITY base | 204f2f295c541596930346ac2e1341ba4300b55b | same V1 |
| PR35 candidate | 80e2741fd6a4052146b7a704810d7a5ccbae1902 | same V1 |
| Published graphical, PR26 | 3185ee16a3dd5b40b8fa81034e341ed6427eb55a | same V1 |
| animation-v2 | fc7f226fd24a44fa2c1411d8cd2a535e7e3e4500 | d1bd636bc1d50166537bfc13b15678308045c181 |
| backup/animation-v1 | b49028b1993580f146f989fc0649bdafe0a33b79 | retain |
| animation-danger-heart | bd782d0a367af19ab43b1aeec08e8957e0488c06 | retain |

Static source reads, not served identity, runtime behavior or proof of deployment. Published graphical index blob `b7faf7a1dc053e9fa28435ee261722814e4abb1a`. Compared animation-v2 to main: diverged, 1 ahead/76 behind, merge base backup/animation-v1. To published graphical: 1 ahead/64 behind, same base. This is not authority to merge, rebase or retire a branch.

## 2. Recovered evidence — source and archive integrity

100 distinct saved files copied read-only (160,797,219 bytes); 100/100 matched saved size metadata; 79/79 image structure checks; 3/3 ZIP CRC checks; no failures in these checks. Sanitized SHA-256 subset in Appendix A; full 100-file manifest retained privately. These establish copies/identities and structure, not security safety, quality, ownership approval or runtime acceptance. No scripts or HTML were executed. Auxiliary captures and pasted text remain private; filenames and fingerprints excluded. Original assets remain in the user's saved files; do not upload raw assets to GitHub.

| Package / file | Recovered evidence / implications |
|---|---|
| Darts_Animation_Engine_V1.zip | 8,307 bytes. README, engine, preview.html, Halve-It module. V1 engine SHA-256 ff3e8b1fc2c2533fabf8540ad1f7379b90dd1c202a9a2a32afc51c05ac02a0e3; Git blob computed from recovered bytes matches all five fetched V1 sources. README expressly calls these symbol/particle prototypes, not exact earlier canvas demos. |
| Darts_Animation_Engine_V2_Draft.zip | 7,471 bytes. Engine, renderers.js, preview.html, README. Draft engine SHA-256 41e675fa8120f8b3b89e2df3774bead96f3857a8172b4bf58e28282a9f535f57, Git blob d712679328071559892f9176d2d0590696fe1f38. Draft not pixel-identical; README retains winner fireworks, bust split, individual choreography as unfinished. Does not bundle Halve-It (intentionally preserves installed module). |
| V2 renderers.js | 6,041 bytes, SHA-256 113dbbb09efdf93b9cbccdf8e6c66bff4d6e7eb55285cb5385e255fed522e000; byte-identical to exact GitHub blob 8176bc9fc52b5826c5692c5b017efc1ffa3b21fa. |
| V2 GitHub engine | 6,383 bytes, SHA-256 04e4e686331f1ecb443c720bd2a2e37b06e7a162b69e0268a37244e3c74a2b0d. Raw archive-to-Git diff confirms two Motown guards, nonnegative rAF time and try/catch around renderPreview. No additional engine difference found in that comparison. |
| preview.html | Both archives contain identical 1,960-byte standalone studio (SHA-256 2a8a80487dcad192e8aa0c4e7e5cf738685616abed99e604a8486adc86650d32). All 25 effects exposed, score/player/speed/sound/reduced controls. V2 ZIP requires existing Halve-It module for its import; do not launch or overwrite the installed module. Recovered studio is not the original individual approved conversational demos. |
| HalveIt_V3.zip, .js, _Source.txt | All three contain identical 4,894-byte JS (SHA-256 3773e622f7981fcb4f0ae8f8dbd0937fbe6f0e69b5a214baf0760e4871b85b09). Preserve jagged slash and ceil rounding (90→45, 45→23). Published graphical module blob 21541b626cd4a5550be009a03a9ed4b73bbf1ed2 is a later version; do not replace with archive. G5E7 newer local recovery remains distinct. |
| darts-handoff-for-chatgpt.md | Recovered historical integration and testing report. Confirms test-only V2, approved artwork not to be replaced with emoji or generic effects; known gaps and API contract. Its historical simulated/display results are not re-executed or newer acceptance. |
| killer-skull.webp family; flaming skull GIFs | Three 144×144 WebP variants, 12 frames, 1,080 ms each; two 12-frame GIF references (1,080 ms each). Graphical branch file killer-skull.webp Git blob 3257d8eb7c701c958af70a7c306d12f82fc2e0d9 matches locally saved **killer-skull-purple.webp**, not the similarly named original. Preserve asset and variants distinctly. |
| Historical killer-test.html | Recovered from Git commit f5dd37439ee298830b73cad274d2f9b73ad06d0f, blob 6e4c5254c0d0157dd8403402f33e0a4a5fdf2fd6, 308,010 bytes, SHA-256 94a0e6551b6408dbb3fc8f01a643fc981abd0bc2acbde8f164a97e4ebb89570c. Historical test-only page, not found at selected current or recovery tips; recoverable by exact commit. Not the new single professional Reaper. |

## 3. Professional functional supersession — source-level conclusion

**NOT SUPERSEDED; retain animation-v2 and backup/animation-v1.** The later published branches use the exact recovered V1 engine bytes. The inspected V2 source adds renderers.js, longer default timing and Motown guards. It neither contains all approved art nor establishes lifecycle acceptance. The local G5E7 candidate has separately reported fingerprints, so it cannot be equated to any published V1/V2 source or presumed visually superseding them without direct comparison.

| Requirement / effect | V2 recovered renderer | Published V1 / outstanding |
|---|---|---|
| maximum / 180 | Three sequential 60 graphics, shared title/particles | Three text 60 impacts; original professional staged impacts/golden explosion not recovered as exact individual preview |
| round9 / Round of 9 | Three sequential 3 graphics | Text marks; original dedicated choreography not verified |
| high / high checkout 100+ | Generic zig-zag | Generic symbol; dedicated artwork outstanding |
| game / Game Shot | Flying dart | Generic symbol; exact dart/shockwave preview pending |
| winner | Trophy | Trophy symbol; fireworks/confetti correction pending, narrow-screen WINNER clipping historically reported |
| nine / nine-darter | Nine bars | Repeated symbols; final professional preview pending |
| bigfish / 170, littlefish / 130, shark / 164 | Animated fish/water, size variants; shark teeth | Symbol plus waves; V2 artwork not superseded |
| champagne / 132 | Bottle/cork and particles | Symbol |
| shanghai / 120 | Animated dragon | Symbol |
| deadeye / 150 | Three bull targets | Symbol |
| bacardi / 151 | Bat | Symbol |
| elite / 167 | Generic zig-zag | Symbol; dedicated artwork outstanding |
| history / 161, deller / 138 | Rotated geometric rays | Symbols |
| classic / 141 | Three darts | Symbol |
| ton / 100 | Gold plaque | Symbol |
| motown / 44 | Rotating record and notes | Symbol; V2 first-frame time/call guards must be retained wherever renderer is ported |
| madhouse / 2 | Generic zig-zag | Symbol; dedicated artwork outstanding |
| hat / 3 bulls, triple19 / 171 | Three bull targets or 57 graphics | Repeated symbols/text |
| horse / white horse | Horse path | Symbol |
| bust | Generic zig-zag | Generic cross; jagged split/correction and individual choreography pending, distinct from Halve-It |
| halve | Existing standalone module, visual adapter | Preserve authoritative scoring, ceil, geometry, overlay lifecycle and cancellation evidence |

25 registered IDs, 24 non-Halve effects; 20 dedicated/grouped V2 paths and four generic fallbacks. The renderer port is a recovery asset, not a verified replacement for exact conversational artwork. V2's 3.8 s standard / 4.3 s winner / 0.85 s reduced base timing contrasts with V1 2.9 s / 4.0 s / 0.85 s; speed clamp 0.5–2 in engine, historical app selector 0.75–2. Preserve approved timing direction, re-confirm exact candidate display. The common title, expanding ring and shared particles overlap choreography; V2 art generally fades by 1.9 s. Handoff reports WINNER clipping, artwork-title overlap, phone/tablet concerns, roundRect compatibility; simulated tablet 37 fps historical only. No new display or speed measurements.

API preservation: all IDs and priorities, DartsAnimationEngine constructor, play/playBest, queue/running/settings, checkoutEffect; named routes require actual dart tokens or unique inference and game rule parity (03). Published graphical index lines 4530–4672: committed turn-log triggers, bounded fresh visits, permutation matching and fallback, undo/resume jump suppression, winner excludes Killer/tie/solo, shared engine Settings preview temporarily overrides enabled/disabled, separate Halve promise queue and pointer blocker. This reveals shared-settings/race and cancellation risks in the old source (not a new reproduced failure); no explicit cancellation API in V1/V2. G5E7 corrections must not be overwritten or falsely credited to these historical sources. No inference of hardened protocol compatibility.

Killer graphical index lines 1506–1895 and 4518–4528: legacy 21-effect random death API Reaper.play(num, deathIndex, rect), scorer picks death index for online log; isolated row canvas queue/skip, not V10 professional single Reaper. Preferences gate gameplay death playback (animations, deaths, OS/app reduced motion); random Settings preview calls the legacy Reaper directly (line 5409). Preview isolation and shared queue must be validated on exact newer candidate. Danger Heart V2 SVG 44px, CSS pulse, 0 lives (not out, previous turn, opponent killer); disable motion through prefs/reduced motion using still class; preserve approved life semantics. Turn highlight transition gp-turn-in .35s, reduced media query and app prefs gating (lines 702–704, 5222); non-classic keypad condition is existing source behavior, not full display acceptance.

## 4. Reaper recovery and outstanding work

Recovered V3–V8 standalone HTML plus Gemini recovered IK/occlusion study and Into the Abyss widget. Durations in source V3 4.5s, V4/V5 4.65s, V6 4.8s, V7/V8 and Gemini study 6s. V8 is a connected rig study, not the professional image-generation master; no HTML playback performed. V10 Reaper and the Purple Soul Orb.png is a recovered 1671×941 still concept with amber eyes, detailed skull, dark robes, purple oblong rift and orb; the number is not embedded in this still. Recovered alternative concepts/arm studies and the two explicit frame 034 review artifacts (full image and hand crop). Do not replace or recreate approved art.

Five original labeled WebP contact sheets recovered, visually inspected, each single image of nine panels, not nine independent full-resolution frames:
- 001–009 opening 0.000–0.533s; 010–018 emergence 0.600–1.133s; 019–027 torso/arm/orb 1.200–1.733s; 028–036 grip/pullback 1.800–2.400s; 037–045 collapse 2.467–3.000s. Labels use roughly 15 storyboard samples/s; sheet 028–036 skips 2.133s, and 034 review image labels 2.200s while sheet 034 labels 2.267s. Preserve both versions and reconcile timeline rather than silently re-index.
- Contact sheet introduces example number 3 at 027; it is not a reusable dynamic-number layer and is obscured/fades on pullback. No proof of corrected anatomical left grip, frame-to-frame continuity, dynamic number retention or complete six-second timing.
- Master concept and sheets remain predominantly purple; later owner requested blue while stating Reaper looks correct. The dream_review_sheet.jpg is a separate blue/white energy review sequence, not equivalent to a corrected V10 master. Preserve historical purple and later blue correction; no recoloring authorized.
- Prior reconstructed feedback: frame 30 correct, 31 wrist incorrect, 32 wrong shoulder/hand; resume at 32 with left hand from behind; 034 crop/review recovered but not accepted. Exact original frame 30–32 messages not retrieved, so these are historical reported instructions; do not certify corrected anatomy from a static frame.
- Actual five Dreamina MP4 files: IDs 1264, 3250, 6129, 6972, 7028. ffprobe metadata each H264 at 1280×720, 121 video frames, 7260/301 (~24.12) average FPS, AAC track; durations respectively 5.056009, 5.061950, 5.056009, 5.056009, 5.056009 seconds. Corrects previous unverified 60fps report. None matches 6s / HD1920×1080 / minimum 30fps preferred 60fps. No playback/audio quality acceptance, no interpolation. An additional auxiliary recording remains private, content not independently classified.
- Missing: exact independent full-resolution (rather than contact sheet) 90 keyframes, 270 interpolated frames and final 360-frame master; original individual celebration previews beyond studio/ported artwork; original clean layers/rig and dynamic number mask if created; final Reaper video, audio synchronization and approved blue revision. No materialized final candidate found.

Historical owner feedback recovered from prior conversation search (retrieval summaries, timestamps UTC; not full verbatim transcript):
- 2026-11-30 16:37:01: insists approved previews be used rather than engine substitutes. Historical assistant reports 180 three impacts/golden explosion, Round of 9 three sets of marks, winner trophy/fireworks/confetti, game dart/shockwave, Halve-It V3 exact.
- 2026-12-13 17:32:53: hand must emerge from rift, not detach; later anatomy/sequence objections.
- 2026-12-13 21:42:29: accepts V9A soul-orb concept; dynamic Killer number, natural finger occlusion, disappearance only entering rift.
- 2026-12-14 00:25:38: oblong portal preferred, six-second, 1920×1080, 60fps and 360-frame production direction; earlier purple concept and left-handed grab. Historical later user's statements specify 30fps minimum, preferably 60.
- 2026-12-14 01:01:33: portal closing at 3s corrected (aim six seconds); 01:04:23 restart V10 batch 001–009, no embedded numbers, anatomical left grip.
- 2026-12-14 02:06:35: latest feedback blue not purple; Reaper appearance correct. This is design feedback, not acceptance of any six-second rendered asset. Prior V3/V9A/V10 approval claims remain design-stage/historical; exact full messages and version binding are incomplete.

Production direction retained: one professional effect instead of random alternatives; head emerges, identifies target, torso leans/rotates, left shoulder extends, elbow unfolds, wrist aligns, left hand closes behind orb without obscuring dynamic number, pulls physically into rift, arm returns before portal closes, closing flash permitted (not slam). No premature target disappearance, detached hand, wrong shoulder, right-hand substitution, or three-second closure. Approve final visual candidate separately.

## 5. Sound and preview requirements

No separately titled sound/audio/.wav/.mp3/.ogg result in saved-file searches; not proof none exist. Audio/media type-filtered list was unavailable (validation failure); scope limitation. Inside recovered V1/V2 sources optional synthesized 440→880 Hz oscillator, .3 second gain fade/stop, AudioContext closes on ended; reduced motion suppresses it. README says V3 Halve-It has no sound; no audio indicators in inspected Reaper HTML prototypes. Historical test page includes oscillator APIs, and six MP4s contain AAC tracks, but these are not verified approved reusable sound effects. Published graphical prefs animSound, animReduced, animOff, anim, halveFx, deaths separate from normal tap sound and caller. Preserve the known short tone, opt-in, timing, preview isolation, cancellation/interruption, audio context teardown, reduced motion and silent mode, attribution/license and environment isolation. No audio playback, sound quality assessment or sync test conducted. Do not extract/reuse the MP4 tracks as app assets without rights/source/owner approval.

## 6. G5E7 and verification boundaries

Owner-supplied G5E7 recovery checkpoint, 542/542 manifest entries, 6/6 checkpoint chain, 534/534 prior recovery, 3/3 fingerprint match; local source bytes not independently downloaded in this task.
| File | G5E7 SHA-256 |
|---|---|
| index.html | 4b448210d51035e607c004a6a0b18ff3574abf9dd90c76d42e2e4b0e9f8d5bd4 |
| animation-engine.js | 600ecd21df0da1acb0a037d40d6a600aad8318b8a39dcfbd2c54c78551a593d9 |
| halveit-anim.js | b56477ddf9073004691208b5641d84eda7f222a3185a01b6f1f7f9e6106ff2b0 |

Chain entries 92, 116, 148, 278, 402, 534; final 542. Existing acceptance G5E1–5 accepted, G5E6 accepted scoped; G5E7 scoped acceptance, 10/10 suites, 1101/1101 overlapping assertions, zero failures; counts not unique tests. Preserve original dirty work status and historical failures. G5-07 harness discrepancy resolved; G5-08 corrected tested scope; G5-10 corrected single-failure scope. G5-FB06 and G5-LD05 deferred unresolved. Diff from G5E5F changes guarded setup/visibility capture/abort registration and nested finally cleanup/recovery, not score arithmetic or core visuals. Full app/gameplay/replacement visibility/physical/Claude/release pending. The 2026-12-16 G5E7 entry in DEVELOPMENT-LOG.md confirms G5E 7/7 within controlled fixtures and G5 5/7; not duplicated as new evidence. Do not duplicate that as new test evidence.

| Gate | Disposition |
|---|---|
| G.1 | Historical scoped acceptance, not newer candidate |
| G.2 | Historical small-screen lifecycle acceptance; exact new candidate pending |
| G.3 | Historical extended lifecycle/preference race scope; exact new candidate pending |
| G.4 | Partial; legacy G4C.5-D diagnostic HOLD, hardened G4-01/02 verification required |
| G.5 | G5E7 scoped historical evidence retained; full acceptance HOLD under newer 3E.2A |
| G.6 | Killer compatibility pending final candidate |
| G.7 | Preview isolation and sound pending final candidate |
| G.8 | Full functional regression pending |
| G.9 | All display compatibility pending (phone, Fold cover/open, Tab S4, portrait/landscape, desktop, large displays, size/theme, reduced motion, positioning and clipping) |
| G.10 | Physical-device and owner acceptance pending; independent Claude and served-identity verification pending |

**3E.2A readiness restriction remains controlling**: original D1/D2 provenance anchors, complete inventory and remaining source classification, Claude review pending; original source/evidence must be preserved. See issue #25 comment 7792237254 and current TESTING-REGISTER.md. Q5a FAIL 617/618, Q5b/PR35 HOLD, rev6e conditional preflight only, legacy diagnostics HOLD, FB06/LD05 unresolved. Option S security-first, P1–P6, applicable minimum 48-hour transition subject to adoption verification, rollback, reciprocal independent testing, exact-candidate approval, all G.1–G.10 and statistics/privacy/legal/integration/physical/served gates preserved. No workflow dispatch/retry, RUN.txt creation, candidate execution, merge, activation or release authorized.


## 7. Approved publication and coordination

Owner direct A&P, 2026-12-19 (exact timestamp unavailable), conversation 05: “Approve UI-05 / ANIM-01 documentation-only publication.” Scope: sanitized inventory and eight management updates, latest branch verification, recovery point, preservation of concurrent work and readback; coordinate 01/02. ChatGPT contributor; Claude reciprocal reviewer pending readiness. Repository drknss89/darts-scorer; branch docs/project-management; recovery/parent cd3e71f5109c625a7f98a11979799d6417767c48.

Issue27 Claude migration ACK 7862120403: UI-05/ANIM-01 independent review not started pending readiness; ChatGPT ACK 7862165895 retains holds. No issue comment or new communication sent. 01 coordinates approvals and c-log; 02 reconciles roadmap without status promotion; owner-routed handoff required. 03 gameplay, 04 graphics, 06 hardened online, 08 security, 09 QA, 10 rights/licensing. Next read-only recovery of missing original previews/clean frames/sound and dependency review, then scoped proposals; no implementation or execution under this approval.

Preserve all 49 roadmap IDs, ownership, priorities, approvals and recovery points; Option S security-first, P1–P6, applicable minimum 48-hour transition subject to adoption verification, rollback, G.1–G.10, reciprocal independent review/testing, exact-candidate owner acceptance and statistics/privacy/legal/integration/physical-device/served-identity gates. 3E.2A readiness HOLD (D1/D2 anchors, inventory, classification and Claude review pending), Q5a FAIL 617/618, Q5b/PR35 HOLD, legacy diagnostic HOLD, hardened G4-01/02 pending, G5-FB06/G5-LD05 deferred unresolved. Rev6e conditional preflight only; Rev6f proposed not approved. No candidate/harness execution, new tests, RUN.txt, workflow dispatch/retry, application edits, raw asset uploads, issue/PR changes, branch lifecycle changes, infrastructure activation, merges or deployments.

## 8. Checkpoint and verification boundary

Source audit complete within specified boundaries; asset recovery partial. Prior integrity results retrieved from preserved inventory, not recomputed during publication. Fresh targeted saved-file search did not reliably return every original; slash-containing branch tree requests rejected by connector, known exact revisions used instead. No local G5E7 source or served identity inferred. Missing assets not declared lost. UI-05 Approved and ANIM-01 In development unchanged. Commit identity and readback recorded in Git history and publication report.

## Appendix A — sanitized saved-copy fingerprints

92 of 100 historical entries included; eight auxiliary captures/pasted text excluded. Five video names reduced to review export IDs to omit prompt text. No raw asset uploaded; rights and visual acceptance not implied. Full private manifest preserved.

| Filename / sanitized label | Bytes | SHA-256 | Classification |
|---|---:|---|---|
| 001-009 - Purple Portal Opening Storyboard.webp | 124548 | `a2933122a143248350cc8ad322586ec6922b05eb09b181807df63010fdaa8131` | Nine-panel storyboard sheet |
| 010-018 - Reaper Emerges Through Purple Lightning.webp | 283294 | `cba4796fc4c1cc7d730b658b7352f03e43461d8e18eac3bc936cc387e7364d8f` | Nine-panel storyboard sheet |
| 019-027 - Reaper’s Soul Orb_ Frames 019–027.webp | 351036 | `68ba7757b5e695521aae1e9be79f64f32b74cad4642569d94e0ee601a83e2bcc` | Nine-panel storyboard sheet |
| 028-036 - Reaper’s Orb Drawn Into the Portal.webp | 334194 | `504a46fee4ac9a8e1ad8d5687a15866a92f65ce4309a0f497ae3fde38b9c9899` | Nine-panel storyboard sheet |
| 037-045 - Purple Portal Collapse Storyboard.webp | 212332 | `cb0359df7c6642eb05b108e40cb8edd1672fab4f34edb40e919eddc2b0f1fbe6` | Nine-panel storyboard sheet |
| DartFusion Soul Reaper’s Purple Rift.png | 1926628 | `0e7801c16d98679aa09b0cf3da69223c1593ccf696b3ae1b44c002785db8a2e9` | Concept/reference image; no acceptance implied |
| darts-handoff-for-chatgpt.md | 9301 | `982c4c0ee508cb44084e5b0600fc3626ee5852d80b9e3d5afa58784f92e236fa` | Historical source / handoff |
| Darts_Animation_Engine_V1.zip | 8307 | `002adb254ec1f409c354f7edea17d487af37482b5dc6b0ed2d43b5915ea90921` | Historical package |
| Darts_Animation_Engine_V2_Draft.zip | 7471 | `6d3ea25532dfd7cbfc5b088e368bbf20d50c358ab93c28b649b2372fb9397bad` | Historical package |
| dream_review_sheet.jpg | 65247 | `2f35c73b39265722f6c6dca43c233946aa35f4a6e82af79b943dd008a5a39005` | Review image |
| Dreamina review export 1264 (MP4) | 11953063 | `2700381ced889192bd70af65fd9be71680ef701e9176e27dbdab35026e571e47` | Video review export; metadata only |
| Dreamina review export 3250 (MP4) | 5161291 | `2ea40b8e4f1135a593c17eef88f89a6fcbd4f4631342dfd99d328f552e71cf64` | Video review export; metadata only |
| Dreamina review export 6129 (MP4) | 7618758 | `00075c7f23d013f701ad97ef57074545d2c4580102e5d19ce7b3e11de88a6c90` | Video review export; metadata only |
| Dreamina review export 6972 (MP4) | 5943588 | `71e430d00e716a3d1c762ab2cbc277f2b218254a81981b42c28416d71bf06dc4` | Video review export; metadata only |
| Dreamina review export 7028 (MP4) | 5783684 | `6d4cb654263677e001d04c56620fabef9935b90ee10051f0b0ee47c1fe1950da` | Video review export; metadata only |
| Electric Purple Rift in Shadow.png | 979232 | `895ebb6c2ab56bc0f30fd8f867eb750c89f5f68e9e7f8df2c75587b2e756c0a8` | Concept/reference image; no acceptance implied |
| Electrified Purple Rift Portal.png | 1506071 | `10508224e7994b47b0b8a86fb977676ce7f30f238a5a212eb4e0245269d6c8ce` | Concept/reference image; no acceptance implied |
| Flaming Skull Animation Frames.gif | 292686 | `b6625287a6f0537971b85257aa61e5f6ec52d69fbf5f2c83e660edb482a96ec5` | Historical animated skull variant |
| Flaming Skull Purple Flame Animation.gif | 354322 | `d9bfdcea41e3cfc1342b52b0b12c84505721a0b8717bd8a17d81faec20c16131` | Historical animated skull variant |
| gemini-reaper-recovered.html | 19105 | `05f4806e3e1570bb26e5d39928afcd80ad25bb678480b6a814589bb5b5070e13` | Standalone source / study; not executed |
| Glowing Purple Rift in Darkness.png | 941444 | `357e15ea0f9236450db65f7f507e7bbd1e9479a4f8be349f16608945f570c270` | Concept/reference image; no acceptance implied |
| Grim Reaper and the Violet Rift.png | 1654111 | `d81b3c5db2e474ae6b992cad7d19d9db93bbadf5354850078a8b1ae09d16ad61` | Concept/reference image; no acceptance implied |
| Grim Reaper and Violet Orb.png | 1790421 | `2efdea61fa59597ad04279fe45b3fd9bc069715695f8a557a4b6b8e41134bff3` | Concept/reference image; no acceptance implied |
| Grim Reaper in a Purple Energy Rift.png | 1368583 | `e50d304276d701d3822de99fa7d640628967c7b1897c2fe3f5ed004db3bbfbc9` | Concept/reference image; no acceptance implied |
| Grim Reaper in a Violet Lightning Portal.png | 1632282 | `2ced9ae162c01954bb487e6ce6e5be4e73eab96fc3e9169f657a2ffb3ad8bffe` | Concept/reference image; no acceptance implied |
| Grim Reaper Reaches for Plasma Orb.png | 2107738 | `e7fab554e2de1ca3b6ca4e307b77dfd522f8565ca167e15e0e3476985a0e41ca` | Concept/reference image; no acceptance implied |
| Grim Reaper Reaches for Purple Orb.png | 2420571 | `7946c100da0f57c66560ab9c7f09da63dd19772bbaa98eb531afaf56439dc21e` | Concept/reference image; no acceptance implied |
| Grim Reaper Reaching for the Orb.png | 1948877 | `5135962025cbeca24ce9651628c2a8fb82a25e9ed4e101e51bbdd5d443faaccd` | Concept/reference image; no acceptance implied |
| Grim Reaper Reaching Toward Energy Orb.png | 2121302 | `ee649e1557da4f8ec0f7c53046f562a97cb11c1c1d6f20aaabf580fb4d16cde4` | Concept/reference image; no acceptance implied |
| Grim Reaper with a Purple Soul Orb.png | 2188740 | `bd1a9349525a2e2903826b58f049d8743ccc89549bebae3d5957646a17b70b18` | Concept/reference image; no acceptance implied |
| Grim Reaper with Violet Energy Orb.png | 2227722 | `5e35ff14f82acab418e5d5bdada3e99dd83d75bad162cb4f200044975bfcdbfe` | Concept/reference image; no acceptance implied |
| HalveIt_V3.js | 4894 | `3773e622f7981fcb4f0ae8f8dbd0937fbe6f0e69b5a214baf0760e4871b85b09` | Historical source / handoff |
| HalveIt_V3.zip | 2319 | `79fea84ad80e5f881e6180d17367fa96e1da68148cc810185d2b73772677f25e` | Historical package |
| HalveIt_V3_Source.txt | 4894 | `3773e622f7981fcb4f0ae8f8dbd0937fbe6f0e69b5a214baf0760e4871b85b09` | Historical source / handoff |
| Hooded Reaper and Purple Energy Orb.png | 1667673 | `eb73b4c3cb47a46d0bf384fa9a439120dad2c8484afcd6f5b9889dba1043aea9` | Concept/reference image; no acceptance implied |
| Hooded Reaper with Purple Energy Orb.png | 1902446 | `5fc25053b226ad464bcf6f23fed4ec3fe280df3dc3fb6847c6c657c56a312602` | Concept/reference image; no acceptance implied |
| Hooded Reaper with Violet Rift.png | 1831919 | `80808ccf222f5b31daaddda9d16f26a81a771d4ee12c4944636f9888a5bf4a2d` | Concept/reference image; no acceptance implied |
| into_the_abyss_widget_v1.html | 1110 | `43936c013abfadec3c545ccdefcc0e59b8dddc3b814eb5b68cc1eb38b20b8024` | Standalone source / study; not executed |
| killer-skull-demon.webp | 174510 | `e76549e39c6d89378f263f6aeb0c5f8d417600914f4d874d88348d014b47f5e2` | Historical animated skull variant |
| killer-skull-purple.webp | 187848 | `0bb496361ed8eb1df29da1293205f93516b367bdba25ff14d7fab44211c26bb4` | Historical animated skull variant |
| killer-skull.webp | 210396 | `feaae310da32d737cab72674c0c61f2482849fc6280b7534c9915d74f091c329` | Historical animated skull variant |
| Neon Grim Reaper Reaching for Orb.png | 2148095 | `e456a568f77ded1a0ac73fc5feb1a06a818fbf69f9f9f6c9eb0b8b142497e143` | Concept/reference image; no acceptance implied |
| Neon Portal Reaper Emergence.png | 2304144 | `6f5d28edbe3ab1b92f1669c6ee8e5be598fb81f6e28ce0a4438ae38f1575e5cc` | Concept/reference image; no acceptance implied |
| Neon Purple Energy Rift.png | 1363134 | `930a4e820ddb9aa87cb071d972b17563bc1a5a548bab4b7c3c0a0aa33390002a` | Concept/reference image; no acceptance implied |
| Neon Purple Lightning Rift.png | 362600 | `fb00526eea002b5d89297c415f636a0747954f515d4ac903e1fcfd7d902117a2` | Concept/reference image; no acceptance implied |
| Neon Purple Rift in Cosmic Mist.png | 1014046 | `7fe959abc43e635bf1f696dc40bf44ac213983cea1d85519e2bb9d9db2152800` | Concept/reference image; no acceptance implied |
| Neon Reaper and Lightning Orb.png | 2175635 | `99f73ad20b218b9b5ddae570da980a189cd4f6b827fcb03d202249fa0aee36c4` | Concept/reference image; no acceptance implied |
| Neon Reaper and Plasma Orb(1).png | 2138472 | `11e5511317c1a29760bb5fac3bb0888ab14ed428d5b2d4bb2f50209e79748aa5` | Concept/reference image; no acceptance implied |
| Neon Reaper and Plasma Orb.png | 2000018 | `9003309a85d1c3bebc0ac70ca741b1682de576e69cd2b15c393d20320d820076` | Concept/reference image; no acceptance implied |
| Neon Reaper and the Energy Orb.png | 2141693 | `b0ba7039f46fdf0bfcb52a43385af25eb69af213cc0c88e8a67c2f22a7b80116` | Concept/reference image; no acceptance implied |
| Neon Reaper Reaches for the Orb(1).png | 2450225 | `40c889ba4f4dc6985120cfcc4c8f02acb1cbf7b610b80fe080f06cd0248f6950` | Concept/reference image; no acceptance implied |
| Neon Reaper Reaches for the Orb.png | 2418295 | `b84108270a0feeb1b24fc5d63b32a1e1423e421c09d67e9ab02a61517641999f` | Concept/reference image; no acceptance implied |
| Neon Reaper Reaching for Plasma Orb.png | 2138341 | `3e5ff9e116fcac563f34c76825d2c98829723d4135f15237bdd1ba6d0b978518` | Concept/reference image; no acceptance implied |
| Neon Reaper Reaching for Plasma.png | 1991617 | `142d2e7205f92cb13b27198c3dd4a831d5bdc5c2f143167c977319dcc04fcf29` | Concept/reference image; no acceptance implied |
| Neon Reaper Reaching for the Orb.png | 2144864 | `90ea26dba70df98d5537cac9edf11a0c48db5dd50815fec889095ee864cb105a` | Concept/reference image; no acceptance implied |
| Neon Reaper: Rift Capture Storyboard.png | 2216227 | `5211dc567f6a00fce317ebc4a13d782dde50a7457d59e6d07027c0d8ab2e88b9` | Concept/reference image; no acceptance implied |
| Neon Skull Reaper and Plasma Orb.png | 2087031 | `33fb01da5f4df6e42870a1b69b08ad96bbc6e143dad47047554e836b715c0dfa` | Concept/reference image; no acceptance implied |
| Neon Storm Reaper and Orb.png | 1894898 | `cd5e9f1b7f7c310618bd4139c3af1ca0e5ba4466faf2b11a6a419212dc099819` | Concept/reference image; no acceptance implied |
| Neon Violet Rift in Darkness.png | 1134980 | `83757869339992f8aa6c7f2c83428189130e7000eddf2cfe060d6c4fe9faafb2` | Concept/reference image; no acceptance implied |
| Neon Violet Rift in the Void.png | 1410279 | `365cadc5e03bc55db44c3f686fd06264d1724c2f727a001f2421abdce8fc0153` | Concept/reference image; no acceptance implied |
| Purple Portal Collapse Storyboard.png | 1823535 | `918c90afe1c098790dcc11cc936d26f06e11b1d49e9bbeec3e6e474b41d53ffb` | Concept/reference image; no acceptance implied |
| Purple Portal Opening Storyboard.png | 1475868 | `9b9cb463f7e5afd5f3c39829228d31d365b1435a87739d6909f97cfc65e23d00` | Concept/reference image; no acceptance implied |
| Purple Rift and Energy Orb.png | 1232968 | `d3b55a1411682e5a0ab189658c9b28f728011b47a95247bd354690d0610269ea` | Concept/reference image; no acceptance implied |
| Reaper Awakens to the Soul Orb.png | 2366560 | `399444942969621ad3c47a4a3788a09f2de0bd85e70061a903519a026c68a97b` | Concept/reference image; no acceptance implied |
| Reaper Emerges Through Purple Lightning.png | 2153458 | `1f7cb914d69157460af11b9b6b6ea681810229233231ad658e7b07668af2c334` | Concept/reference image; no acceptance implied |
| Reaper Emerging Through Purple Rift.png | 1672771 | `edf2c903ab4d19241e6a495a1ac178a04e28b8a9b48de318fb2dba5699e8326e` | Concept/reference image; no acceptance implied |
| Reaper Grasping a Violet Rift.png | 1941848 | `0cbabe7f49ff5adc3ff3177ad46abd82e35ded74f88a52266e92ba7a467b208f` | Concept/reference image; no acceptance implied |
| Reaper Holding a Violet Energy Orb.png | 2037737 | `dbf720541a69e638be67c8c227c1f9de739b690b42ee8e5ce73e93216245007e` | Concept/reference image; no acceptance implied |
| Reaper Reaches for the Purple Orb.png | 2449668 | `c3e24a7f682bda5027b1b1c176969b9aba39dc2600445c16c2f5b6a8311459b2` | Concept/reference image; no acceptance implied |
| Reaper Reaching for Electric Orb.png | 2143964 | `a358060ae9c776bb662a7384e7395de37b11df3c666584409a36399ec7518f65` | Concept/reference image; no acceptance implied |
| Reaper Reaching for the Orb.png | 2380958 | `2059a9a19126f3253110dcc8e1104f00bcb1b7d6f892f21ddd4210c604775d1f` | Concept/reference image; no acceptance implied |
| Reaper Reaching for the Purple Orb(1).png | 2247846 | `c6a8564672fce12543c45c8a61aca81fef88128d649ef7a7ea8a0df59cbe1fd4` | Concept/reference image; no acceptance implied |
| Reaper Reaching for the Purple Orb.png | 2457223 | `e2a5cf118e49810a142605dbdac0d4facadba0cea76bb73669fd894347909eba` | Concept/reference image; no acceptance implied |
| reaper-reference-contact.jpg | 39294 | `90ccab677637b391771b81ccfb550b1178a6d2de03a9492bdf0038d185d963b0` | Review image |
| reaper-rift-v3.html | 5837 | `311f8c2998252ce933fa9ff8a27988204bc8afbb38379c1dd29acb914360643d` | Standalone source / study; not executed |
| reaper-rift-v4.html | 6943 | `1ddb4d04fefc160ea024afdde6503b2a3bf420eecff565b17753b3fdb3afd990` | Standalone source / study; not executed |
| reaper-rift-v5.html | 6979 | `01646e1dd6249d7c065c7d7f030d8336bb2a111a352b8e24b046928ebaffcece` | Standalone source / study; not executed |
| reaper-rift-v6.html | 5930 | `eaa8b914099debf4a233ad34635348428fb6aaf0c11d1e5721ed33348a1f90fa` | Standalone source / study; not executed |
| reaper-rift-v7.html | 6042 | `f0f0eb0814d306ad1b296a2211fa62064093ee4984d6b9ade6159b083c00ad83` | Standalone source / study; not executed |
| reaper-rift-v8.html | 6519 | `874482b7248fd38b752548b0231aa65cb49a1088da40e4433e13351163311c0c` | Standalone source / study; not executed |
| reaper_034_hand_review.png | 524690 | `a765064c08f6c520a319aa7868d4fea987efa2c80323cc72e0063dc5af17c1c0` | Review image |
| reaper_034_interpolated.png | 2017223 | `3e3e3a6d81cb19e99950285c94e2a2b63e5220405970b8f784b12827fd8e1f48` | Review image |
| Reaper’s Blazing Purple Soul Orb.png | 2045114 | `0d298c7c7de4a2f5f9a986d0a5686ab7a25db7e149ddadeff4e59d0602c84792` | Concept/reference image; no acceptance implied |
| Reaper’s Near Grasp of the Orb.png | 2127983 | `57b592412d6c9d7fd79b77ce94c3a9658338c0840ebe3a5672724b2a498efe26` | Concept/reference image; no acceptance implied |
| Reaper’s Orb Drawn Into the Portal.png | 2381563 | `c9ab3d0922ed8c07e217f3057b64cc0eb82f33ce271cc3bebe588999b18bd200` | Concept/reference image; no acceptance implied |
| Reaper’s Radiant Soul Orb.png | 1783311 | `6e9ba6f0f40cad0566570a8f084e134de261c5689d2588d1b121697b5552b304` | Concept/reference image; no acceptance implied |
| Reaper’s Soul Orb: Frames 019–027.png | 2452291 | `850d92da158da567161f3cfd1d5623c52e2fa46ce1996fbe5b42b5eb269ab8e4` | Concept/reference image; no acceptance implied |
| Rift Opening: Nine-Frame Purple Energy Sequence.png | 1625421 | `f6e4f6427f4f997bd3d27c35026fcd8e346343969b7d452bdae106460803af84` | Concept/reference image; no acceptance implied |
| Riftborn Reaper and Violet Orb.png | 1854230 | `98ac6f19c27bb6a082df58d0ba1cf73b1b29e47c5277ee91b1c9db75d158fef6` | Concept/reference image; no acceptance implied |
| V10 Reaper and the Purple Soul Orb.png | 1745620 | `d67f6297b9507c8f2e2a08328ac12408254cf519d834e70ef0b42143064b68e2` | V10 still concept |
| Violet Lightning Rift in Cosmic Mist.png | 1532683 | `59cd02a1bbe641868523e03f1e30ded5e97af31d5581116b99db12d4cf59f139` | Concept/reference image; no acceptance implied |
| Violet Rift Formation Contact Sheet.png | 1453464 | `ee21d1efbd58138e078108bbe60252bfb87f093e5a5ef3d4bdd9bc5d7baa0724` | Concept/reference image; no acceptance implied |
