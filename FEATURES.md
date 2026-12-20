# iOS 端新增功能清单

全部来自 `ios-only.patch`，基线 OpenMinis **1.15**，去掉改名/贡献者区块。
入口均在 iOS 设置或聊天界面，**没有任何内购 / 授权 / 破解相关代码**。

## 一、越狱/巨魔设备能力

| 功能 | 入口 | 存储键 | 说明 |
|---|---|---|---|
| JIT 内核加速 | 设置 › Agent Tools › Linux Acceleration › JIT Kernel | `agent.linux.acceleration.mode` = `jit` | 重新启用 iSH ARM64 JIT 发射器；`ISHKernel.m` 用 `brk #0xf00d` 向 StikDebug 申请 RX 区域 → `vm_remap` 建 RW 别名 → 写 `mov w0,#42; ret` 自检 → 交给 libish。无调试器时 SIGTRAP/SIGBUS handler 兜底不崩 |
| JIT 引导 UI | 同上 › Set Up JIT… | — | 检测 `stikjit://` / `stikdebug://` / `apple-magnifier://`；Code Region 16–96MB；显示 Debugger 是否附加 |
| 设备环境 shell | 设置 › Agent Tools › Runtime Environment | `agent.run.environment` = `app` / `device` / `hybrid` | 越狱/TrollStore 检测（有根/无根/隐根/巨魔）后才出现；device 用 `posix_spawn` 直调真机 `/var/jb/bin/sh`；hybrid 先 `command -v` 再回退 iSH |
| 真机文件读写 | 同上 | — | device 模式下 `file_read` / `file_write` / `file_edit` 直通 iOS 文件系统：白名单 + 敏感路径 deny + `/System /usr /bin` 写保护；`/var/minis` 仍映射 App 沙盒 |
| TrollStore entitlements | `src/ios/Minis-TrollStore.entitlements` | — | `platform-application`、`no-sandbox`、`dynamic-codesigning`、`allow-jit`、`disable-library-validation`、`get-task-allow`、`increased-memory-limit` |

## 二、权限与工具

| 功能 | 入口 | 存储键 | 说明 |
|---|---|---|---|
| 权限系统 V2 | 设置 › Permissions › Approval Mode / Action Categories | `agent.permission.mode`、`agent.permission.override.<类别>` | 五级授权（跟随全局/总是允许/每会话一次/总是询问/从不）、三全局模式（自动/手动/允许全部）、四级风险 low/medium/high/**blocked**（blocked 永不被 Allow All 绕过）、8 类 override、`ShellCommandAnalyzer` 14 种风险原因并看穿 `sh -c '…'` |
| 工具按需加载 | 设置 › Agent Tools › Tool Loading | `agent.tools.loadingMode` | `auto` / `onDemand` / `alwaysOn`；onDemand 只保留 4 个核心工具完整 schema，其余 stub + 新增 `load_tool_docs`；模式冻结在会话上保 prompt cache |

## 三、LLM 请求链路优化

| 功能 | 存储键 | 说明 |
|---|---|---|
| 系统提示静态/动态拆分 | — | `stableSystemPrompt` + `buildDynamicPrompt()`，动态半每会话冻结 `frozenDynamicPrompt` |
| 日期粒度 | `agent.model.optimization.global` | `yyyy-MM-dd HH:00` → `yyyy-MM-dd`，免得每小时掉前缀缓存 |
| Anthropic cache breakpoint 预算 | — | 最多 4 个 breakpoint 的 `AnthropicCacheBudget.plan` |
| 图片回收迟滞 | — | 老图片一次回收 20→10，减少前缀重写 |
| 优化开关与 Linux 加速解耦 | `agent.model.optimization.global` / per-model `agent.model.optimization.<modelID>` | DeepSeek/Claude 有 per-model 开关 |
| 会话内冻结 | `SessionInferenceConfig.optimizationMode` | 切换开关不影响正在跑的会话 |

## 四、聊天 UI

| 功能 | 存储键 | 说明 |
|---|---|---|
| 连续工具调用折叠 | `chat.collapseToolRuns` | 一组工具调用折成一条 |
| 思考块全屏 | — | 长 reasoning 全屏阅读 + 一键复制 |
| 会话内搜索 | — | 搜索消息并跳转 |
| shell 进度条 | — | 工具卡内显示进度 |

## 五、iOS 14 兼容（行李，不算功能，但补丁里最大的一块）

- 部署目标 16 → **14.0**（Xcode 所有配置 + Theos Makefile）
- `Shared/Compat/` 9 个 + `Shared/Compat14/` 4 个兼容层（约 4.6k 行）
- **VAD 被编译掉**：`RealTimeCutVADLibrary` 的 xcframework 最低 15.6 → `-DIOS14_NO_VAD`，
  `VADWrapper.init?()` 返回 nil；iOS 14 上**麦克风语音输入不可用**，TTS/播报不受影响
- SPM 本地化：`SwiftAnthropic 2.2.0` 从远程改 `deps/spm/` 本地，`.iOS(.v13)`，
  `URLSession.data(for:)` / `bytes(for:)` 换成 continuation + delegate 重写
- 10 个 Python 迁移/审计脚本进 `tools/`

## 六、未包含（已按要求剔除）

- ❌ `Minis → Minis Pro` 改名：`Info.plist` / pbxproj / 30 个 Swift 文件 / 88 条 xcstrings 键
- ❌ AboutView 贡献者区块：`sakknn` / QQ 群链接 / `minis-pro-contributor.jpg`
- ❌ Android 端（原仓库里整体回退到 1.14，这里完全不包含）
