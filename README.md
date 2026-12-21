# minis-pro-kit — Minis 1.15 的 iOS 二次修改（剔除改名/贡献者）

来源：`https://github.com/3173270152/minis-ci-build` 的 `feature.patch`（22.8 MB、1801 文件、
基于 OpenMinis 1.15），**剔除**以下两类内容后只保留 iOS 端的实质改动：

- ❌ 「Minis → Minis Pro」改名（`Info.plist` / pbxproj / 30 个 Swift 文件 / 88 条 xcstrings 键 / control / 改名脚本）
- ❌ AboutView 的贡献者区块（`sakknn` / QQ 群链接 / `minis-pro-contributor.jpg`）

剔除后 `src/ios` 中 `Minis Pro`、`sakknn`、`minis-pro-contributor` 出现次数为 **0**
（extract.py 每次产出都自检）。

## 为什么仓库里没有 23 MB 的补丁本体

patch 太大（22.9 MB），没法走 GitHub API 直接提交。**提取是可复现的**：
`extract.py` 从上游下载 `feature.patch` → 打到 1.15 → 剔除改名/贡献者 → 重新输出成
`ios-only.patch`。仓库只存这个脚本（10.6 KB）。

## 文件

| 文件 | 说明 |
|---|---|
| `extract.py` | **核心**：产出 `ios-only.patch`（逻辑见下） |
| `FEATURES.md` | 功能清单（入口 / 存储键 / 说明） |
| `ish-jit.patch` | 给 OpenMinis/ish-arm64 的 JIT 区域入口（`ish_jit_install_region`） |
| `patch_appgroup.py` | 修侧载（无 App Group entitlement）时启动 SIGTRAP |
| `.github/workflows/produce-patch.yml` | 手动跑：产出 `ios-only.patch` artifact |
| `.github/workflows/build-ipa.yml` | 手动跑：extract → 依赖 → xcodebuild → `Minis-unsigned.ipa` |

## 用法

```bash
# 1. 干净的 1.15
git clone --depth 1 --branch 1.15 https://github.com/OpenMinis/OpenMinis.git app

# 2. 出补丁（同时把 app/ 留在已打补丁状态）
python3 extract.py app --out ios-only.patch

# 3. 或：在别的 clone 上应用它
cd another-1.15-clone && git apply --binary ../ios-only.patch
```

`extract.py` 做的事：

1. `git apply --binary feature.patch`（从 `3173270152/minis-ci-build` main 下载）
2. 全量把 `"Minis Pro"` 替换回 `"Minis"`（src/ios、control、tools、docs…）
3. 删 `tools/brand_rename.py`（改名脚本本身）
4. 删 pbxproj 里 `minis-pro-contributor.jpg` 的 4 处引用 + 删该 jpg
5. `Info.plist`：只把 `CFBundleDisplayName`/`CFBundleName` 改回 `Minis`
   （`LSApplicationQueriesSchemes` 的 3 个 StikDebug scheme 是 JIT 功能，保留）
6. `AboutView.swift`：回到 1.15 版 + 只保留 iOS 14 API 迁移
   （`foregroundStyle`→`foregroundColor`、`textSelection`→`compatTextSelection`、`Section(header:)`…）
7. `Localizable.xcstrings`：删掉 88 条「已改名」的重复 key（它们改回来都撞上 1.15 已有的 key），
   其余条目全部保留（只把字面 `Minis Pro` 换回 `Minis`）——作者自己的 zh-Hans 措辞修订也保留，
   例如 `Ask Once` → 本会话询问一次、`Bypass` → 全部放行、`LLM Providers` → LLM 服务商
8. `git add` 保留路径（`src/ios/ deps/spm/ patches/ tools/ docs/ Makefile THEOS.md control layout/ deps/build_ish.sh`）
   → `git diff --cached --binary` → `ios-only.patch`（398 文件，22.9 MB）
9. 自检：产物里不得出现 `Minis Pro` / `sakknn` / `minis-pro-contributor`

参考 SHA-256（ubuntu-latest，2026-12-21 产出）：

```
3552918471f0834c7bd2db0b603f1bcc61932114a040f975233c45c9ffa84459  ios-only.patch
```

## 审计（A = 上游 patch 结果，B = 本产出）

- 文件：A 改 1742 个，B 398 个；A−B 差集只有 src/android（1326）、scripts 的 8 个测试脚本、
  `.gitignore`、`THIRD_PARTY_LICENSES.md`、`tools/brand_rename.py`、4 个纯改名回退后与 1.15
  完全相同的 Swift 文件、贡献者 jpg —— 均为有意取舍（Android / 1.14 回退噪声，与本仓库无关）。
- 共有文件：A 与 B 不同的只有 30 个 —— 26 个是纯 `Minis Pro→Minis` 替换，另外是 Info.plist、
  pbxproj、xcstrings、AboutView、control（各自只含预期的删改）。
- 已知取舍：上游 patch 顺手删了 iOS 单测脚本（`scripts/ios-unit-tests*`）和 mcp-cli 测试、
  改了 `scripts/register_locale.py` 一行路径 —— 这些不进本补丁（与 IPA 构建无关，且是 1.14 回退副作用）；
  `.gitignore`、`THIRD_PARTY_LICENSES.md` 也保持 1.15 原样。

## 基线

- OpenMinis `1.15`（commit `6eda552`，Merge pull request #491）
- 只含 iOS 端：上游 patch 里 Android 部分整体回退到 1.14，这里完全不包含
- `MARKETING_VERSION = 1.6.0` / `CURRENT_PROJECT_VERSION = 7` 保留（不是改名，是版本号）

## 边界

`deps/spm/` 是 vendored 的第三方包（SwiftAnthropic 2.2.0、RealTimeCutVADLibrary 1.0.14），
`Resources/husk-jit.js` 来自 Husk（GPL-2.0-or-later），`silero_vad*.onnx` 是 VAD 模型。
`Minis-TrollStore.entitlements` 只在 TrollStore / 越狱签名下生效。
