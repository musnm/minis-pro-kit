# OpenMinis 1.16 feature port — startup crash under investigation

**No usable release is available.** The previously published IPA was withdrawn to draft after the user reported an immediate launch crash. Build and signature checks passing did not establish runtime correctness. Do not use the earlier download links or treat the build as a finished product.

This branch uses official **OpenMinis 1.16** as the application baseline. Product identity remains Minis; this is a community-modified build, not an official upstream release.

## Current blocking defect

The device crash report has not yet been supplied, so the cause of the reported crash is **not confirmed**. Source inspection found that launch-time `SoulStore.refreshCache` reaches two forced App Group URL unwraps in `AIChatViewModel+RequestBudget.swift`; a separate launch migration also force-unwraps the URL. iOS returning nil can therefore trap before the first scene.

`clean116/launch_appgroup_fixups.py` keeps a real granted group unchanged, falls back to this app's private Application Support for storage reads when the group is missing, and skips the group migration when no group URL exists. It does not remove entitlements, guess another app's container or change the UI. `clean116/check_launch_appgroup.py` executes the actual getters with present and missing group URLs. These changes do **not** establish that the device crash is fixed; its `.ips` stack is still needed.

There is no automatic publication of a replacement. Full ModKit integration and device JIT/provider/UI acceptance remain incomplete.

## Pinned inputs

| Input | Commit |
|---|---|
| Official application | `OpenMinis/OpenMinis@91901db77349579890c2449d607a19e93caf5274` |
| Feature/JIT patch donor | `3173270152/minis-ci-build@3266dc7d4694096aff518da1ef3d5dbb91a99408` |
| ModKit source | `musnm/minis-mod-kit@ed1f10e5807918f3492157519a2ba228b8768e8b` |

The 1.15 checkout is used only as the old patch's three-way merge ancestor, never as the application baseline. Compatibility-only iOS 14 rewrites are not carried into this port. Original license notices remain; personal contributor UI/artwork and the donor product rename are removed.

## Historical build evidence — not runtime acceptance

- [Source 51855475485](https://github.com/musnm/minis-pro-kit/actions/runs/51855475485) passed source assembly, official provider/home/localization assertions, 78 changed-surface Swift parse checks and targeted Web-module checks.
- [Native dependencies 51744966885](https://github.com/musnm/minis-pro-kit/actions/runs/51744966885) built successfully.
- [Archive 51855776987](https://github.com/musnm/minis-pro-kit/actions/runs/51855776987) passed 814 production Swift parse checks, Release archive, main-app/three-extension signing and entitlement checks, and packaging. **That is the build now reported to crash.**
- Reports are retained: [provenance](reports/51855776987/assembly-provenance.json), [signatures](reports/51855776987/signatures.json), [archive result](reports/51855776987/xcodebuild-tail.log).

The network/JIT category merge preserves the official netfs/xnet block. Source contracts preserve official tool snapshots and ensure extension tools execute once in the actual execution dispatcher. None of these source checks proves launch or device functionality.

## Feature scope

See [FEATURES.md](FEATURES.md) and [source-stage integration report](reports/51855475485/modkit-integration.json). Historical reports are not rewritten.

Host access, analysis tools, persona, browser scripts, relay/quota, GitHub, terminal and context-window hooks were compiled; official cloud backup and Live Activity were retained. Module 06 is partial: HTTPS decryption is not implemented and forwarding/rules/CONNECT are runtime-unverified. Modules 01/02/04/12/13/14 are not integrated. The full request is not complete.

Original Add Provider views and their hierarchy are preserved. Scoped settings observation, deferred toolbar presentation and nonblocking environment detection are included, but the reported provider freeze has not passed runtime acceptance. JIT needs a real-device executable-region self-test and actual iSH execution, not simply signature permissions or a linked symbol.

The prior archive used Xcode 26.6 / iPhoneOS 26.5 SDK. Unavailable iOS 27 fold/toolbar calls use no-op fallbacks; identical iOS 27 behavior is not claimed. Application decryption, signature-validation bypasses, trust-cache modification and kernel exploit implementations are not included.
