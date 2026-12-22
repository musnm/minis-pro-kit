# minis-pro-kit — Minis 1.15 的 iOS 二次修改（只剔除作者个人标签）

来源：`https://github.com/3173270152/minis-ci-build` 的 `feature.patch`（22.8 MB、1801 文件、
基于 OpenMinis 1.15）。**只**剔除：

- ❌ 「Minis → Minis Pro」改名（`Info.plist` / pbxproj / 30 个 Swift 文件 / 88 条 xcstrings 键 / control / 改名脚本）
- ❌ AboutView 的贡献者区块（`sakknn` / QQ 群链接 / `minis-pro-contributor.jpg`）

**别的都在**：iOS14 兼容层、JIT substrate、设备 shell、权限 V2、工具加载、prompt 缓存优化、
xcstrings 的 zh-Hans 修订、`scripts/`（含 iOS 单测脚本、minis-mcp-cli 测试）、`.gitignore`、
`THIRD_PARTY_LICENSES.md`、`Makefile`/`THEOS.md`/`control`、vendored SPM（deps/spm）、
`docs/IOS14_COMPAT.md`、`patches/`、`tools/`、`deps/build_ish.sh`。

> 只有 Android（`src/android` 1326 个 + `scripts/check_android_locale.py`）按你说的「安卓不用管」不包含。

## 补丁本体就在仓库里

`ios-only.patch` 已提交（**409 文件，24,034,608 bytes**）——不依赖上游仓库：

```
sha256   a7c77386f3ad09fff3961b0cafecd0f6de58c387943b7cc1173f08fd211b992b
```

由 `publish-patch` workflow 用 CI 的 GITHUB_TOKEN `git push` 进 main
（GitHub Contents API 单文件 1 MB 上限，所以没走 API）。

## 文件

| 文件 | 说明 |
|---|---|
| `ios-only.patch` | **补丁本体**（24 MB，409 文件，`git apply --binary` 到 OpenMinis `1.15`） |
| `FEATURES.md` | 功能清单（入口 / 存储键 / 说明） |
| `extract.py` | 可选：从上游 feature.patch 重新推导 `ios-only.patch`（审计 / 再生） |
| `ish-jit.patch` | 给 OpenMinis/ish-arm64 的 JIT 区域入口（`ish_jit_install_region`） |
| `patch_appgroup.py` | 修侧载（无 App Group entitlement）时启动 SIGTRAP |
| `.github/workflows/publish-patch.yml` | CI 生成并提交 ios-only.patch |
| `.github/workflows/build-ipa.yml` | 手动跑：apply 仓库内 ios-only.patch → 依赖 → xcodebuild → `Minis-unsigned.ipa` |
| `.github/workflows/produce-patch.yml` | 可选：从上游重算并出 artifact（核对用） |

## 用法

```bash
git clone --depth 1 --branch 1.15 https://github.com/OpenMinis/OpenMinis.git app
git clone https://github.com/musnm/minis-pro-kit.git kit
cd app && git apply --binary ../kit/ios-only.patch
```

或 Actions 手动触发 `build-ipa` → 下载 artifact `Minis-unsigned-ipa`。

## extract.py 做了什么（可复现）

1. `git apply --binary feature.patch`（从 `3173270152/minis-ci-build` main 下载）
2. 全量把 `"Minis Pro"` 替换回 `"Minis"`（src/ios、control、tools、docs、scripts…）
3. 删 `tools/brand_rename.py`（改名脚本本身）
4. 删 pbxproj 里 `minis-pro-contributor.jpg` 的 4 处引用 + 删该 jpg
5. `Info.plist`：只把 `CFBundleDisplayName`/`CFBundleName` 改回 `Minis`
   （`LSApplicationQueriesSchemes` 的 3 个 StikDebug scheme 是 JIT 功能，保留）
6. `AboutView.swift`：回到 1.15 版 + 只保留 iOS 14 API 迁移
7. `Localizable.xcstrings`：删掉 88 条「已改名」的重复 key（改回来都撞上 1.15 已有的 key），
   其余条目全部保留（只把字面 `Minis Pro` 换回 `Minis`）——作者自己的 zh-Hans 措辞修订也保留
8. 路径集合 = 保留前缀（含 `scripts/`、`.gitignore`、`THIRD_PARTY_LICENSES.md`）∪ 已被删的 tracked 文件
   （`git ls-files`，否则 patch 里删除的文件会丢）→ `git add -A` → `git diff --cached --binary`
9. 自检：产物里不得出现 `Minis Pro` / `sakknn` / `minis-pro-contributor`

## 审计（A = 上游 patch 结果，B = 本产出）

- A 改 1742 个文件；B 改 409 个。A−B = 1333，全是这几类：
  `src/android` 1326、`scripts/check_android_locale.py` 1、`tools/brand_rename.py` 1、
  贡献者 jpg 1、4 个「只被改过名」的 Swift（改回 `Minis` 后与 1.15 完全一致，故不出现在 diff 里）
- 共有文件里 A≠B 的只有 30 个：26 个是纯 `Minis Pro→Minis` 替换，另外 4 个是
  Info.plist / pbxproj / xcstrings / AboutView（各自只含预期的删改）
- 新加回的 11 个文件（scripts 9 个 + `.gitignore` + `THIRD_PARTY_LICENSES.md`）内容与 A 逐字节相同

## 基线

- OpenMinis `1.15`（commit `6eda552`，Merge pull request #491）
- `MARKETING_VERSION = 1.6.0` / `CURRENT_PROJECT_VERSION = 7` 保留

## 边界

`deps/spm/` 是 vendored 的第三方包（SwiftAnthropic 2.2.0、RealTimeCutVADLibrary 1.0.14），
`Resources/husk-jit.js` 来自 Husk（GPL-2.0-or-later），`silero_vad*.onnx` 是 VAD 模型。
`Minis-TrollStore.entitlements` 只在 TrollStore / 越狱签名下生效。
