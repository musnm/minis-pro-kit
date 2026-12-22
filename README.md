# minis-pro-kit — Minis 1.15 的 iOS 二次修改（剔除改名/贡献者）

来源：`https://github.com/3173270152/minis-ci-build` 的 `feature.patch`（22.8 MB、1801 文件、
基于 OpenMinis 1.15），**剔除**以下两类内容后只保留 iOS 端的实质改动：

- ❌ 「Minis → Minis Pro」改名（`Info.plist` / pbxproj / 30 个 Swift 文件 / 88 条 xcstrings 键 / control / 改名脚本）
- ❌ AboutView 的贡献者区块（`sakknn` / QQ 群链接 / `minis-pro-contributor.jpg`）

剔除后 `src/ios` 中 `Minis Pro`、`sakknn`、`minis-pro-contributor` 出现次数为 **0**。

## 补丁本体就在仓库里

`ios-only.patch` 已提交（22.9 MB，398 文件）——**不再依赖上游仓库**：

```
ios-only.patch   23,953,449 bytes
sha256           3552918471f0834c7bd2db0b603f1bcc61932114a040f975233c45c9ffa84459
```

它是 `publish-patch` workflow 用 CI 的 GITHUB_TOKEN 直接 `git push` 进 main 的
（GitHub Contents API 单文件 1 MB 上限，所以没走 API）。

## 文件

| 文件 | 说明 |
|---|---|
| `ios-only.patch` | **补丁本体**（23 MB，398 文件，`git apply --binary` 到 OpenMinis `1.15`） |
| `FEATURES.md` | 功能清单（入口 / 存储键 / 说明） |
| `extract.py` | 可选：从上游 feature.patch 重新推导 `ios-only.patch`（审计 / 再生用） |
| `ish-jit.patch` | 给 OpenMinis/ish-arm64 的 JIT 区域入口（`ish_jit_install_region`） |
| `patch_appgroup.py` | 修侧载（无 App Group entitlement）时启动 SIGTRAP |
| `.github/workflows/publish-patch.yml` | CI 生成并提交 ios-only.patch（这次就是这么放进去的） |
| `.github/workflows/build-ipa.yml` | 手动跑：apply 仓库内 ios-only.patch → 依赖 → xcodebuild → `Minis-unsigned.ipa` |
| `.github/workflows/produce-patch.yml` | 可选：从上游重算并出 artifact（核对用） |

## 用法

```bash
git clone --depth 1 --branch 1.15 https://github.com/OpenMinis/OpenMinis.git app
git clone https://github.com/musnm/minis-pro-kit.git kit      # 或只下 ios-only.patch
cd app && git apply --binary ../kit/ios-only.patch
```

或直接 Actions 手动触发 `build-ipa` → 下载 artifact `Minis-unsigned-ipa`。

## extract.py 做了什么（可复现性）

1. `git apply --binary feature.patch`（从 `3173270152/minis-ci-build` main 下载）
2. 全量把 `"Minis Pro"` 替换回 `"Minis"`（src/ios、control、tools、docs…）
3. 删 `tools/brand_rename.py`（改名脚本本身）
4. 删 pbxproj 里 `minis-pro-contributor.jpg` 的 4 处引用 + 删该 jpg
5. `Info.plist`：只把 `CFBundleDisplayName`/`CFBundleName` 改回 `Minis`
   （`LSApplicationQueriesSchemes` 的 3 个 StikDebug scheme 是 JIT 功能，保留）
6. `AboutView.swift`：回到 1.15 版 + 只保留 iOS 14 API 迁移
7. `Localizable.xcstrings`：删掉 88 条「已改名」的重复 key（改回来都撞上 1.15 已有的 key），
   其余条目全部保留（只把字面 `Minis Pro` 换回 `Minis`）——作者自己的 zh-Hans 措辞修订也保留，
   如 `Ask Once` → 本会话询问一次、`Bypass` → 全部放行
8. `git add` 保留路径 → `git diff --cached --binary` → `ios-only.patch`（398 文件）
9. 自检：产物里不得出现 `Minis Pro` / `sakknn` / `minis-pro-contributor`

## 审计（A = 上游 patch 结果，B = 本产出）

- 文件：A 改 1742 个，B 398 个；A−B 差集只有 src/android（1326）、scripts 的 8 个测试脚本、
  `.gitignore`、`THIRD_PARTY_LICENSES.md`、`tools/brand_rename.py`、4 个纯改名回退后与 1.15
  完全相同的 Swift 文件、贡献者 jpg —— 均为有意取舍。
- 共有文件：A 与 B 不同的只有 30 个 —— 26 个是纯 `Minis Pro→Minis` 替换，另外是 Info.plist、
  pbxproj、xcstrings、AboutView、control（各自只含预期的删改）。

## 基线

- OpenMinis `1.15`（commit `6eda552`，Merge pull request #491）
- 只含 iOS 端：上游 patch 里 Android 部分整体回退到 1.14，这里完全不包含
- `MARKETING_VERSION = 1.6.0` / `CURRENT_PROJECT_VERSION = 7` 保留

## 边界

`deps/spm/` 是 vendored 的第三方包（SwiftAnthropic 2.2.0、RealTimeCutVADLibrary 1.0.14），
`Resources/husk-jit.js` 来自 Husk（GPL-2.0-or-later），`silero_vad*.onnx` 是 VAD 模型。
`Minis-TrollStore.entitlements` 只在 TrollStore / 越狱签名下生效。
