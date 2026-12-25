# OpenMinis 1.16 功能迁移状态

本分支唯一应用基线是官方 `OpenMinis/OpenMinis@91901db77349579890c2449d607a19e93caf5274`。旧 1.15 仅用于还原补丁祖先；`ios-only.patch` 是历史文件，不是本次应用构建入口。产品仍为 Minis，不采用“Minis Pro”身份。这是社区修改构建，不是上游官方发布。原始许可证声明保留，个人贡献者页面、图片与产品改名不迁移。

## 已实际通过的检查

- [源码 run 51855475485](https://github.com/musnm/minis-pro-kit/actions/runs/51855475485)：源码组装、官方服务商/首页与本地化断言、78 个变更范围 Swift 文件解析、Web 模块针对性检查通过。
- [原生 run 51744966885](https://github.com/musnm/minis-pro-kit/actions/runs/51744966885)：原生依赖与分析工具 rootfs 构建成功。
- [归档 run 51855776987](https://github.com/musnm/minis-pro-kit/actions/runs/51855776987)：814 个生产 Swift 文件解析通过；完整 Release `xcodebuild archive` 成功；主程序和三个扩展签名、权限核对及 IPA 打包全部成功。
- 签名报告：[signatures.json](reports/51855776987/signatures.json)；来源记录：[assembly-provenance.json](reports/51855776987/assembly-provenance.json)。

**安装与真机行为未验证；构建成功不等于完整功能验收通过。完整 ModKit 请求仍未完成。**

## 原补丁的功能性迁移

| 功能 | 当前实现范围 | 尚需证明 |
|---|---|---|
| iSH JIT | ARM64 发射器、签名授权的 RW/RX 区域申请与返回 42 自检、调试器供区后备路径已编译进应用 | 真机申请执行区成功，并实际执行 iSH 翻译代码 |
| JIT 设置入口 | Agent Tools 的 Linux Acceleration、区域大小、Debugger、JIT 状态与引导入口 | 状态与实际引擎一致 |
| 设备/混合 shell | App / Device / Hybrid 路由、异步环境探测与刷新、设备文件操作约束 | 环境标签与真实 shell 能力匹配 |
| TrollStore entitlement | 原权限保留，主程序和全部扩展已正常 ad-hoc 签名且逐项核对通过 | 安装后的实际权限效果；并非 App Store 签名 |
| 权限系统 V2 | 授权模式、动作类别、风险分析与阻断规则已迁移且编译通过 | 真机交互与调用行为 |
| 工具按需加载 | auto / onDemand / alwaysOn、load_tool_docs 及会话冻结 | 完整模型请求链路 |
| 模型优化 | 静态/动态提示、日期粒度、cache breakpoint 预算、图片回收迟滞、全局/模型开关与会话冻结 | 实际请求与会话行为 |
| 聊天功能 | 工具折叠、思考阅读、搜索和 shell 进度的功能性增量；保留官方页面基线 | 运行时与官方界面/本地化对照 |

不迁移旧补丁的 iOS 14 兼容层、部署目标回退或禁用 VAD 设置。本次成功归档使用 Xcode 26.6 / iPhoneOS 26.5 SDK；对该 SDK 不支持的 iOS 27 fold/toolbar API 使用明确的无操作后备，不声称 iOS 27 对应行为已保持一致。

## ModKit 集成范围

固定输入：`musnm/minis-mod-kit@ed1f10e5807918f3492157519a2ba228b8768e8b`。源码阶段机器报告：[modkit-integration.json](reports/51855475485/modkit-integration.json)。该历史报告的 `compile: pending` 记录的是组装时刻；后续完整应用归档成功见上述归档 run，不改写历史报告。

| 模块 | 状态 |
|---|---|
| 03 host access | 宿主文件访问、工具分派及写操作确认入口已接入并编译；真机未验证 |
| 05 reverse toolchain | 分析工具分派、iSH 运行路由与工具 rootfs 已接入并编译；应用内执行未验证 |
| 07 persona injection | 注入实际模型请求站点，编译通过；运行时未验证 |
| 08 browser scripts | 浏览器 document-start 脚本挂接与 JS 检查通过；真机未验证 |
| 09 relay/quota | 账号编辑、登录/额度客户端、系统信任与可选账号 pin 已接入并编译；真机未验证 |
| 15 GitHub | 源码与实际工具分派已接入并编译；真机未验证 |
| 16 terminal | 终端设置与 shell 调用钩子已接入并编译；真机未验证 |
| 17 context window | 上下文窗口与压缩决策钩子已接入并编译；模型会话未验证 |
| 10 cloud backup / 11 Live Activity | 沿用官方功能，不以重复实现替代 |
| 06 proxy | 部分：设置/CA 文件处理已编译；上游缺 HTTPS issuer，未实现 HTTPS 解密；转发/规则/CONNECT 未做运行检查 |
| 01 / 02 / 04 / 12 / 13 / 14 | 未集成，不把占位入口或文档计为完成 |

App 加密保护绕过、签名验证绕过、内核利用和信任缓存修改不在交付范围内。正常签名与非绕过功能继续保留。

## 服务商卡死

官方 Add Provider 视图和 sheet 层级通过源码一致性断言，没有用移动页面或改写本地化绕过问题。已补回供体中被兼容层清理误丢的功能性防卡顿改动：设置页只订阅导航目标变化、异步接收后读取新值，工具栏弹出设置延后到下一个主队列周期；异步设备环境探测也保留。这些变更已随本次完整应用归档编译通过。

仍需在本次构建上实际添加、取消和重新打开服务商，才能确认卡死已消失；目前不声称已通过该真机验收。
