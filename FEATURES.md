# OpenMinis 1.16 功能迁移状态

本分支唯一应用基线是官方 `OpenMinis/OpenMinis@91901db77349579890c2449d607a19e93caf5274`。旧 1.15 仅用于还原补丁祖先；`ios-only.patch` 是历史文件，不是本次应用构建入口。产品仍为 Minis，不采用“Minis Pro”身份。原始许可证声明保留，个人贡献者页面、图片与产品改名不迁移。

## 检查级别

- 源码组装、官方服务商/首页源码与本地化断言：已通过。
- 77 个变更范围 Swift 文件语法解析及 Web 模块针对性检查：已通过。
- 原生依赖与分析工具 rootfs：已构建成功。
- 应用完整归档、签名、IPA：尚未通过。
- 真机 JIT、服务商添加、环境识别及界面行为：未验证。

以上依据为源码 run [51805137985](https://github.com/musnm/minis-pro-kit/actions/runs/51805137985)、原生 run [51744966885](https://github.com/musnm/minis-pro-kit/actions/runs/51744966885)。本次归档见 [51806096513](https://github.com/musnm/minis-pro-kit/actions/runs/51806096513)。**源码存在、语法通过不等于功能已经可用。**

## 原补丁的功能性迁移

| 功能 | 当前实现范围 | 尚需证明 |
|---|---|---|
| iSH JIT | ARM64 发射器接入、签名授权的 RW/RX 区域申请与返回 42 自检、调试器供区后备路径 | 真机申请执行区成功，并实际执行 iSH 翻译代码 |
| JIT 设置入口 | Agent Tools 的 Linux Acceleration、区域大小、Debugger、JIT 状态与引导入口 | 状态与实际引擎一致；不同安装环境行为 |
| 设备/混合 shell | App / Device / Hybrid 路由，异步环境探测与刷新，设备文件操作约束 | 越狱/TrollStore 标签与真实 shell 能力匹配 |
| TrollStore entitlement | 保留原权限，归档后正常 ad-hoc 签名并逐项核对主应用/扩展权限 | 新归档上的签名检查通过及真机效果 |
| 权限系统 V2 | 授权模式、动作类别、风险分析与阻断规则的源码迁移 | 真机交互与调用行为 |
| 工具按需加载 | auto / onDemand / alwaysOn、load_tool_docs 及会话冻结 | 完整模型请求链路 |
| 模型优化 | 静态/动态提示、日期粒度、cache breakpoint 预算、图片回收迟滞、全局/模型开关与会话冻结 | 实际请求与会话行为 |
| 聊天功能 | 工具折叠、思考阅读、搜索和 shell 进度的功能性增量；保留官方页面基线 | 运行时与官方界面/本地化对照 |

不迁移旧补丁的 iOS 14 兼容层、部署目标回退或禁用 VAD 设置。本次构建对 Xcode 26.5 无法编译的 iOS 27 fold/toolbar API 使用明确的无操作后备；这不代表 iOS 27 对应行为已保持一致。

## ModKit 集成范围

固定输入：`musnm/minis-mod-kit@ed1f10e5807918f3492157519a2ba228b8768e8b`。准确机器报告：[modkit-integration.json](reports/51805137985/modkit-integration.json)。

| 模块 | 状态 |
|---|---|
| 03 host access | 文件/目录与宿主访问源码、实际工具分派及写操作确认入口已接入；真机未验证 |
| 05 reverse toolchain | 分析工具分派、iSH 运行路由与工具 rootfs 已接入；应用内执行未验证 |
| 07 persona injection | 提示词注入挂接到实际请求站点；运行时未验证 |
| 08 browser scripts | 浏览器 document-start 脚本挂接与 JS 语法检查通过；设备未验证 |
| 09 relay/quota | 账号编辑、登录/额度客户端、系统信任与可选账号 pin；针对性客户端检查通过，设备未验证 |
| 15 GitHub | 模块源码与实际工具分派已接入；设备未验证 |
| 16 terminal | 终端设置与 shell 调用钩子已接入；设备未验证 |
| 17 context window | 上下文窗口与压缩决策调用钩子已接入；模型会话未验证 |
| 10 cloud backup / 11 Live Activity | 沿用官方功能，不以重复实现替代 |
| 06 proxy | 部分：设置/CA 文件处理已接入；上游缺 HTTPS issuer，未实现 HTTPS 解密；转发/规则/CONNECT 未做运行检查 |
| 01 / 02 / 04 / 12 / 13 / 14 | 未集成，详见机器报告；不把占位入口或文档计为完成 |

App 加密保护绕过、签名验证绕过、内核利用和信任缓存修改不在交付范围内。正常签名与非绕过功能继续保留。**完整 ModKit 请求仍未完成。**

## 服务商卡死

官方 Add Provider 视图、sheet 层级与本地化通过源码一致性断言，没有恢复旧版“移动页面/改写本地化”的绕路方案。但这不等于已复现并修好卡死：必须在本次构建上实际添加、取消和重新打开服务商后才能给出结论。
