# OpenMinis 1.16 feature port — in progress

This branch rebuilds the official **OpenMinis 1.16** application. It is not a renamed product, and old IPA overlays are not outputs of this rebuild.

## Pinned inputs

| Input | Commit |
|---|---|
| Official application | `OpenMinis/OpenMinis@91901db77349579890c2449d607a19e93caf5274` |
| Feature/JIT patch donor | `3173270152/minis-ci-build@3266dc7d4694096aff518da1ef3d5dbb91a99408` |
| ModKit source | `musnm/minis-mod-kit@ed1f10e5807918f3492157519a2ba228b8768e8b` |

The 1.15 checkout is used **only as the old patch's three-way merge ancestor**, never as the application baseline. `clean116/port_sources.py` records merge conflicts and per-file deltas. Compatibility-only iOS 14 rewrites are not carried into the 1.16 application. Original license notices remain; personal contributor UI/artwork and the donor product rename are removed.

## Actual verification status

- [Source run 51824470104](https://github.com/musnm/minis-pro-kit/actions/runs/51824470104) passed source assembly, official provider/home/localization assertions, and **77 changed-surface Swift parse checks**. The actual relay settings view also **typechecked against the iOS SDK**, and relay URL/pin/account isolation and Web-module checks passed. This is not full application compilation or a device test.
- The source contract now verifies that extension tools execute **exactly once in the execution dispatcher**, and that snapshot construction is byte-identical to official 1.16. This fixes the wrong-switch hook exposed by [archive 51809589227](https://github.com/musnm/minis-pro-kit/actions/runs/51809589227): the hook had entered the snapshot switch, leaving `snapshot` uninitialized instead of dispatching the extension tool.
- [Native run 51744966885](https://github.com/musnm/minis-pro-kit/actions/runs/51744966885) succeeded: all five native dependencies and the analysis-tool guest rootfs were built.
- [Archive run 51827041547](https://github.com/musnm/minis-pro-kit/actions/runs/51827041547) was dispatched with source `51824470104` and native `51744966885`. No successful archive or IPA has yet been established for this revision.
- `clean116/sign_app.py` uses normal ad-hoc signing, merges the original TrollStore entitlement file and checks the embedded main-app and extension entitlements. It has **not yet passed on a new archive**.
- **No new IPA is ready.** No on-device JIT, provider-sheet responsiveness, environment-label, or runtime UI/localization result has passed.

## Toolchain adaptations

Earlier archives failed on references to iOS 27 APIs absent from the iPhoneOS 26.5 SDK and relay-settings String interpolation. The source pipeline applies `clean116/sdk_archive_fixups.py` and `clean116/web_archive_fixups.py` before packaging sources. Existing toolbar/menu structure is retained, but unavailable reserved-region, bar-item visibility-priority and vertical-bar trait hooks are omitted in this SDK build. This is a compile-time fallback, **not proof of identical iOS 27 fold/toolbar behavior**. The runner used Xcode 26.6 with the iPhoneOS 26.5 SDK.

## Feature scope

See [FEATURES.md](FEATURES.md) and the machine-readable [current integration report](reports/51824470104/modkit-integration.json).

ModKit source hooks cover host access, analysis tools, persona, browser scripts, relay/quota, GitHub, terminal and context-window modules. Official cloud backup and Live Activity are retained. Module 06 has CA-file handling and proxy settings, but its upstream HTTPS issuer is missing; HTTPS decryption is not implemented and forwarding/rules/CONNECT remain runtime-unverified.

Modules 01 dynamic injector, 02 kernel/trust-cache, 04 hook compiler, 12 decryptor, 13 sideload toolkit and 14 branding are not integrated. **The full ModKit request is not complete.** Application decryption and implementations that bypass signature validation are not included. Normal code signing and non-bypass functionality remain in scope.

The original official Add Provider views and presentation hierarchy are preserved by byte-level source assertions. Those assertions do not establish that the reported freeze has been fixed; adding, cancelling and reopening a provider must still be exercised on the built application. JIT similarly needs a real-device executable-region self-test and actual iSH execution, not just entitlement or source inspection.
