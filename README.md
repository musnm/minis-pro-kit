# minis-pro-kit — Minis 1.15 的 iOS 二次修改（剔除改名/贡献者）

来源：`https://github.com/3173270152/minis-ci-build` 的 `feature.patch`（32MB、1801 文件、
基于 OpenMinis 1.15），**剔除**以下两类内容后重新抽取，只保留 iOS 端的实质改动：

- ❌ 「Minis → Minis Pro」全部改名（`Info.plist` 显示名、pbxproj 的
  `INFOPLIST_KEY_CFBundleDisplayName`、30 个 Swift 文件与 88 条 xcstrings 键）
- ❌ AboutView 的贡献者区块（`sakknn` / QQ 群链接 / `minis-pro-contributor.jpg`）

剔除后 `src/ios` 中 `Minis Pro`、`sakknn`、`minis-pro-contributor` 出现次数为 **0**
（已逐文件扫描确认，含 xcstrings / plist / pbxproj）。

## 文件

| 文件 | 说明 |
|---|---|
| `ios-only.patch` | 22.8MB，397 个文件，`git apply --binary` 应用到 OpenMinis `1.15` 标签即可 |
| `FEATURES.md` | 功能清单（按重要度排序，含入口与存储键） |
| `.github/workflows/build-ipa.yml` | 在 macOS runner 上打出 `Minis-unsigned.ipa` |

## 用法

```bash
git clone --depth 1 --branch 1.15 https://github.com/OpenMinis/OpenMinis.git app
cd app
git apply --binary /path/to/ios-only.patch
```

然后按 `deps/build_ish.sh` + `xcodebuild` 正常构建；CI workflow 里就是完整流程
（顺带 `patch_appgroup.py` 修侧载 App Group 崩溃、`ish-jit.patch` 补 JIT 入口）。

## 基线

- OpenMinis `1.15`（commit `6eda552`，Merge pull request #491）
- 补丁是**纯 iOS 端**：原仓库里 Android 部分整体回退到 1.14，这里完全不包含
- 版本号仍是 `1.6.0` / `CURRENT_PROJECT_VERSION = 7`（该改动保留，未回退）

## 边界

补丁里 `deps/spm/` 是 vendored 的第三方包（SwiftAnthropic 2.2.0、RealTimeCutVADLibrary 1.0.14），
`Resources/husk-jit.js` 来自 Husk（GPL-2.0-or-later），`silero_vad*.onnx` 是 VAD 模型。
`Minis-TrollStore.entitlements` 只在 TrollStore / 越狱签名下生效。
