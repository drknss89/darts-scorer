# QA runner: file reference (blocker c)

This table records what each workflow and tool file in this PR is, so a reviewer can tie it to the reviewed C1.1 revision 3 (`proposal/infra-automation` @ `58ab2098e315d78f142003cc1b6e24503c5ecc97`).

- **Unchanged** rows are byte-identical to their C1.1 R3 source, so the C1.1 review covers them.
- **Changed** rows are reviewed as the unified diff in `.github/qa-selftest/C1.1-R3-to-QA.diff`.
- **New** rows are reviewed in this PR.

`test_qa_tools.py` (`Reference`) fails if any listed sha256 is stale, if a file under these folders is missing from the table, if an "unchanged" row no longer equals its source hash, or if the delta diff changed without this table.

The three pinned-hash checks in the C1.1 suite (`C1Diff`, `C1Review`, `Manifest`) pin C1.1's **own** review materials on the proposal branch. They fail only when this PR's tools are copied over that branch for regression runs, which is expected, and they need no change. This table is the reference for the QA delta instead.

| File | sha256 | C1.1 R3 source and sha256 | Status |
|---|---|---|---|
| `.github/ci/chrome-offline` | `afd6e6f516d8be83047ac2f7e7865a7f7f89ed8149bcbc4fd1bb2846506aafc1` | - | new for the QA runner |
| `.github/ci/chrome_offline.py` | `2247f7ca7e8323afd62c8caafc6ac6ccf63599a4b6d6c8e5302ef90c69e24956` | - | new for the QA runner |
| `.github/ci/ci_isolation_check.py` | `05022eabcd30241d34846cd68e28da21d91acd1fd48e825264fde8a25d7bd8f3` | `proposals/infra/ci/ci_isolation_check.py` `05022eabcd30241d34846cd68e28da21d91acd1fd48e825264fde8a25d7bd8f3` | unchanged from C1.1 R3 |
| `.github/ci/ci_lib.sh` | `1cd4a4b467e29bc43c3fd3125bd88f85ec3b20ce6a3eb8acb8b48c9f24017c51` | `proposals/infra/ci/ci_lib.sh` `1cd4a4b467e29bc43c3fd3125bd88f85ec3b20ce6a3eb8acb8b48c9f24017c51` | unchanged from C1.1 R3 |
| `.github/ci/ci_run.sh` | `e2eb9975f4b9c74d24de4d2957669eb88ae79c1247ea445187890c0eec7ebf16` | `proposals/infra/ci/ci_run.sh` `e2eb9975f4b9c74d24de4d2957669eb88ae79c1247ea445187890c0eec7ebf16` | unchanged from C1.1 R3 |
| `.github/ci/ci_sandbox.sh` | `a8aef2092feba80b82f8839c7d3cc1f13fc2dbb94e19e5a737468ae775892ddb` | `proposals/infra/ci/ci_sandbox.sh` `e3d1c16ef16b53dcd418bbe60728a7f90a46fd7c65b71883ee3dba8f5ee0a71f` | changed for the QA runner |
| `.github/ci/ci_targets.py` | `850eaeb6c63e86eee4a7251da08cc014c2c1cfdc479e15c2cc18fcc1b6394337` | `proposals/infra/ci/ci_targets.py` `f898a6a2562dcf3d068c4b24dfa687318e44907fff1522a579250b21e6665ea8` | changed for the QA runner |
| `.github/ci/cleanup_verify.py` | `7d8514e7a67432898dc6ccef977db5518a42d53963d18205a71e53d6246ff46d` | `proposals/infra/ci/cleanup_verify.py` `7d8514e7a67432898dc6ccef977db5518a42d53963d18205a71e53d6246ff46d` | unchanged from C1.1 R3 |
| `.github/ci/emulator_runner.py` | `a5770293157a014fb723757b43109f6229cccc8ac1bff89d519b6c26423f8946` | `proposals/infra/ci/emulator_runner.py` `89210efe22e210b11e4d6abbc137a1b70b0fc8dee9a7d3fbb6eeedb0d59bcd60` | changed for the QA runner |
| `.github/ci/evidence_collect.py` | `efb956a163d670d815a96716fa90a3a7b7027713af5e0bde0193cefb39efb8f0` | `proposals/infra/ci/evidence_collect.py` `c215ac0072644faae4a6cac4233613273f0f2a7a04e8a18a1866c9ef2c15e22c` | changed for the QA runner |
| `.github/ci/evidence_publish.py` | `77550050a4cb303adc770658c3e3384d8154111d26f2f472a6bfaf147484e5e3` | `proposals/infra/ci/evidence_publish.py` `77550050a4cb303adc770658c3e3384d8154111d26f2f472a6bfaf147484e5e3` | unchanged from C1.1 R3 |
| `.github/ci/exec_trust.py` | `0fe7f04b07fb55aae097639a95d15b2f3b023f5432cc90c00a62cc7e4f634dfd` | `proposals/infra/ci/exec_trust.py` `0fe7f04b07fb55aae097639a95d15b2f3b023f5432cc90c00a62cc7e4f634dfd` | unchanged from C1.1 R3 |
| `.github/ci/fetch_binaries.py` | `17158d1f20548a96a18330f0c2728164de21d90eb58c4e6d67e275edec30e80a` | `proposals/infra/ci/fetch_binaries.py` `468b77a8ad0295484d00624b41467abc6fc3647edfed3c05273d3f482e982d09` | changed for the QA runner |
| `.github/ci/lockfile_review.py` | `b3563443d39c48850c3f3c7990d82ae4fc3272ef7335416b8a6b9459529ffa97` | `proposals/infra/inspect/lockfile_review.py` `b3563443d39c48850c3f3c7990d82ae4fc3272ef7335416b8a6b9459529ffa97` | unchanged from C1.1 R3 |
| `.github/ci/netns_lo_up.py` | `0cac8ac7970875eac5c77dd94b332806d3eb7cc74cd6087db915bdf8253a3867` | `proposals/infra/ci/netns_lo_up.py` `0cac8ac7970875eac5c77dd94b332806d3eb7cc74cd6087db915bdf8253a3867` | unchanged from C1.1 R3 |
| `.github/ci/qa_report.py` | `9a474e3a3e10614ece4f0195f2fa03e067f8a9efce251f9853e3abb852cbc001` | - | new for the QA runner |
| `.github/ci/qa_request.py` | `88bb9c6e50fe18ac335739f2044c80c6f1f512aa5413ddbe4fb164b67ff149ce` | - | new for the QA runner |
| `.github/ci/qa_sdk.py` | `dfbcd1892f49773a54e9720b507705f92e723dd882631756c84f7e68cc7d04d4` | - | new for the QA runner |
| `.github/ci/sandbox_fs.py` | `586c5405a0c2d0fb46fb911b9780e844342008af50dbf55a0514d52953b607cc` | `proposals/infra/ci/sandbox_fs.py` `586c5405a0c2d0fb46fb911b9780e844342008af50dbf55a0514d52953b607cc` | unchanged from C1.1 R3 |
| `.github/ci/trusted_path.py` | `181d567dc98af472c0049b72522e16d498718af29758404c947c0e9ab61ab432` | `proposals/infra/ci/trusted_path.py` `181d567dc98af472c0049b72522e16d498718af29758404c947c0e9ab61ab432` | unchanged from C1.1 R3 |
| `.github/ci-tests/BINARIES-PROPOSED.md` | `2fc29e9a43adc26886e596b378c420cdc96f9b098405e626e20103ddf7a8b8b5` | - | new for the QA runner |
| `.github/ci-tests/requirements.txt` | `8e97e0ca57b03e409e146d5a9ba78c8e8616f8386430ec3c7ec00cc6d8f84c87` | - | new for the QA runner |
| `.github/ci-tests/targets.json` | `52a7d3ca3938f5404f83b24b937083b2c05179d69704fa01885570b33782589b` | `proposals/infra/ci-tests/targets.json` `b61cfd654ec396ae2c4e69572769a311cba7c0fb1130dd0496a1a34ddab9378f` | changed for the QA runner |
| `.github/ci-tests/r0/package-lock.json` | `8abfa6db372ab0e623e0db97dbb61d3fe13d0b9d33a98eb7dcbe484b3f07ee59` | - | new for the QA runner |
| `.github/workflows/emulator-deps-prepare.yml` | `2b8a30772136e57d1814d27904fcc7ce642342b1da4766d1dba290cdbfb7ca20` | `proposals/infra/workflows/ci-tests/emulator-deps-prepare.yml` `2b8a30772136e57d1814d27904fcc7ce642342b1da4766d1dba290cdbfb7ca20` | unchanged from C1.1 R3 |
| `.github/workflows/emulator-tests.yml` | `30e2027a95d8aae450259b86dbe2f0c2bef12d0a897aa3b77edf9da78113685c` | `proposals/infra/workflows/ci-tests/emulator-tests.yml` `30e2027a95d8aae450259b86dbe2f0c2bef12d0a897aa3b77edf9da78113685c` | unchanged from C1.1 R3 |
| `.github/workflows/qa-tests.yml` | `081c09a6e400ed0cfbe0778163f8b206b0d096ce9f335499e3ca6d0a61d941d9` | - | new for the QA runner |

Delta diff `.github/qa-selftest/C1.1-R3-to-QA.diff` sha256: `253dfff2471f566c5eb265257b41c39f8df8c51c49114d52f3e903b242323c0d`
