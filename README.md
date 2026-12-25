# OpenMinis 1.16 feature port (in progress)

This branch is a clean rebuild against **OpenMinis 1.16**, not a renamed product or a continuation of the earlier IPA overlays.

## Pinned inputs

| Input | Commit |
|---|---|
| Official application | `OpenMinis/OpenMinis@91901db77349579890c2449d607a19e93caf5274` |
| Original Pro feature/JIT patches | `3173270152/minis-ci-build@3266dc7d4694096aff518da1ef3d5dbb91a99408` |
| ModKit source | `musnm/minis-mod-kit@ed1f10e5807918f3492157519a2ba228b8768e8b` |

The 1.15 checkout is used **only to reconstruct the old patch's three-way merge ancestor**. The application checkout is the exact official 1.16 commit. `clean116/port_sources.py` records conflicts and per-file deltas rather than resolving them with `-X ours/theirs`. `clean116/normalize_compat.py` removes line-equivalent compatibility rewrites. All other differences remain subject to explicit porting.

The old safe overlays, provider-sheet workaround, localization rewrite and entitlement deletion are not run. `clean116/sign_app.py` performs normal ad-hoc signing, merges the original TrollStore entitlement file and verifies all embedded values. That script has not yet run on a new archive.

## Actual status

- [Source run 51745475465](https://github.com/musnm/minis-pro-kit/actions/runs/51745475465) succeeded: the 75 changed-surface production Swift files parsed, official provider/home/localization source assertions passed, and executable relay/pin and Web-module checks passed. This is **not** a full application compilation or a device test.
- [Native run 51744966885](https://github.com/musnm/minis-pro-kit/actions/runs/51744966885) is rebuilding the dependencies. Its guest analysis-tool rootfs job passed; its macOS dependency job is still running.
- Archive requires explicitly selected successful source/native run IDs; cancelled runs are no longer default inputs.
- **No new IPA is ready, no new archive has been signed, and device functionality has not passed.** Old artifacts are not a result of this clean rebuild.
- ModKit source hooks cover 03 host access, 05 analysis tools, 07 persona, 08 browser scripts, 09 relay/quota, 15 GitHub, 16 terminal and 17 context window. Official cloud backup and Live Activity remain in place. Module 06 has CA file handling and proxy settings, but HTTPS certificate issuance/decryption is not implemented; forwarding/rules/CONNECT remain device-unverified. See [`reports/51745475465/modkit-integration.json`](reports/51745475465/modkit-integration.json) for the exact scope.
- Modules 01 dynamic injector, 02 kernel/trust-cache, 04 hook compiler, 12 decryptor, 13 sideload toolkit and 14 branding are not integrated. The full ModKit request is therefore **not complete**.
- Real TrollStore/iSH JIT execution, device-environment labels, adding AI providers without hanging, and runtime UI/localization remain unverified. Source checks do not establish these behaviors.

Application decryption and implementations that bypass signature validation are not included. Normal code signing and non-bypass functionality remain in scope. Original code-license notices are retained; personal contributor UI/artwork is removed.
