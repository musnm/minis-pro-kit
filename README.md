# OpenMinis 1.16 feature port — build available, device validation pending

This branch rebuilds the official **OpenMinis 1.16** application. Product identity remains Minis. This is a community-modified build, **not an official upstream release** and not a repackaged older IPA.

## Download

- [Signed TrollStore IPA — 221,649,112 bytes](https://github.com/musnm/minis-pro-kit/releases/download/openminis-1.16-ts-51855776987/OpenMinis-1.16-TrollStore.ipa)
- [Release page, matching application source, checksums and reports](https://github.com/musnm/minis-pro-kit/releases/tag/openminis-1.16-ts-51855776987)
- [Matching modified application source archive](https://github.com/musnm/minis-pro-kit/releases/download/openminis-1.16-ts-51855776987/OpenMinis-1.16-source.tar.gz)

IPA SHA-256:

```text
8dc1a6d8083dc17c9ed544e4105a64a33bb8cac8384415a533cee217a3132e90
```

**Prerelease: installation and real-device behavior have not been verified. The full ModKit request is not complete.** Back up existing Minis data before replacing an installation: this package retains `com.openminis.app` and the official app group. It is ad-hoc signed, not App Store signed. No iOS-version-specific install/JIT compatibility is promised.

## Pinned inputs

| Input | Commit |
|---|---|
| Official application | `OpenMinis/OpenMinis@91901db77349579890c2449d607a19e93caf5274` |
| Feature/JIT patch donor | `3173270152/minis-ci-build@3266dc7d4694096aff518da1ef3d5dbb91a99408` |
| ModKit source | `musnm/minis-mod-kit@ed1f10e5807918f3492157519a2ba228b8768e8b` |

The 1.15 checkout is used **only as the old patch's three-way merge ancestor**, never as the application baseline. Compatibility-only iOS 14 rewrites are not carried into the 1.16 application. Original license notices remain; personal contributor UI/artwork and the donor product rename are removed.

## Actual verification status

- [Source run 51855475485](https://github.com/musnm/minis-pro-kit/actions/runs/51855475485) passed source assembly, official provider/home/localization assertions, **78 changed-surface Swift parse checks**, and targeted Web-module checks.
- [Native run 51744966885](https://github.com/musnm/minis-pro-kit/actions/runs/51744966885) built the native dependencies and analysis-tool guest rootfs successfully.
- [Archive run 51855776987](https://github.com/musnm/minis-pro-kit/actions/runs/51855776987) passed **814 production Swift parse checks**, full Release `xcodebuild archive`, ad-hoc signing, embedded entitlement verification for the main application and all three extensions, and IPA packaging.
- [Publication run 51864364932](https://github.com/musnm/minis-pro-kit/actions/runs/51864364932) verified the existing IPA checksum and build provenance, then published that same IPA without rebuilding or re-signing it.
- Reports: [assembly provenance](reports/51855776987/assembly-provenance.json), [embedded signatures/entitlements](reports/51855776987/signatures.json), [full archive result](reports/51855776987/xcodebuild-tail.log).
- **Not device-validated:** installation, JIT executable-region self-test and actual iSH translated execution, provider-sheet responsiveness, environment labels, runtime UI/localization and feature behavior.

The network/JIT category merge now keeps the complete official netfs/xnet code unchanged, with no extra closing tokens between categories. Source contracts also preserve official tool snapshot assignment and verify that extension tools execute once in the actual execution dispatcher.

## Toolchain adaptations

The successful archive used **Xcode 26.6 / iPhoneOS 26.5 SDK**. Existing toolbar/menu structure is retained, but reserved-region, bar-item visibility-priority and vertical-bar trait calls absent from that SDK are omitted. This is a compile-time fallback, **not proof of identical iOS 27 fold/toolbar behavior**.

## Feature scope and remaining work

See [FEATURES.md](FEATURES.md) and the [source-stage integration report](reports/51855475485/modkit-integration.json). The latter records `compile: pending` at source assembly time; subsequent full compilation is established by the successful archive above. Historical reports are not rewritten.

ModKit source hooks cover host access, analysis tools, persona, browser scripts, relay/quota, GitHub, terminal and context-window modules. Official cloud backup and Live Activity are retained. Module 06 has CA-file handling and proxy settings, but its upstream HTTPS issuer is missing; **HTTPS decryption is not implemented**, and forwarding/rules/CONNECT remain runtime-unverified.

Modules 01 dynamic injector, 02 kernel/trust-cache, 04 hook compiler, 12 decryptor, 13 sideload toolkit and 14 branding are not integrated. Application decryption, signature-validation bypasses, trust-cache modification and kernel exploit implementations are not included. Normal code signing and non-bypass functionality remain in scope.

Original official Add Provider views and presentation hierarchy remain unchanged. The donor's scoped settings observation and deferred toolbar-presentation changes are included, alongside nonblocking device-environment detection. They **do not establish that the reported provider freeze is fixed**: adding, cancelling and reopening a provider still requires a runtime check on this build. JIT also needs the real-device executable-region self-test and actual iSH execution, not merely an entitlement or a successfully linked symbol.

## Source and build

The release source archive contains the modified application tree, pinned iSH source with its JIT patch, original license notices and build recipes. `BUILD-REPRODUCTION.md` in that archive describes the pinned inputs and native/guest dependency build sources. The port, native-build, archive and signing recipes used for this IPA are also available at commit `c40bbeafe45a3ed057a8930d1b8614f214a07c4a`.
