# OpenMinis 1.16 功能迁移状态

> **启动闪退阻塞，之前的 IPA 已撤回草稿。当前没有通过启动验收的成品。** 用户报告旧包点开即退出；之前的编译、签名和打包成功不能作为可用性证明。尚无设备 `.ips`，不能确定此次闪退的具体原因。
>
> 源码审查发现启动预读 SOUL.md 路径及目录迁移仍强制解包 App Group URL。已修复这一条件性启动缺陷：真实分组目录存在时保持不变，缺失时应用内部存储读取退回本应用 Application Support，迁移则跳过；不删除权限、不猜测其它应用容器、不改 UI。源码 run [51873229019](https://github.com/musnm/minis-pro-kit/actions/runs/51873229019) 中，真实存储 getter 的“分组存在/缺失”执行检查和 78 个 Swift 文件解析通过。**这还不能证明用户此次闪退已解决。** 新归档不自动发布。

本分支唯一应用基线是官方 `OpenMinis/OpenMinis@91901db77349579890c2449d607a19e93caf5274`。旧 1.15 仅用于还原补丁祖先；`ios-only.patch` 是历史文件，不是本次应用构建入口。产品仍为 Minis，不采用“Minis Pro”身份。这是社区修改构建，不是上游官方发布。原始许可证声明保留，个人贡献者页面、图片与产品改名不迁移。

## 历史构建检查，不是功能验收

- [源码 run 51855475485](https://github.com/musnm/minis-pro-kit/actions/runs/51855475485)：源码组装、官方服务商/首页与本地化断言、78 个变更范围 Swift 文件解析、Web 模块针对性检查通过。
- [原生 run 51744966885](https://github.com/musnm/minis-pro-kit/actions/runs/51744966885)：原生依赖与分析工具 rootfs 构建成功。
- [归档 run 51855776987](https://github.com/musnm/minis-pro-kit/actions/runs/51855776987)：814 个生产 Swift 文件解析通过；完整 Release 归档、主程序和三个扩展签名核对及 IPA 打包成功。**这是现已报告启动闪退的构建。**
- 历史签名报告：[signatures.json](reports/51855776987/signatures.json)；来源记录：[assembly-provenance.json](reports/51855776987/assembly-provenance.json)。

**启动验收失败；JIT、环境识别、服务商添加及完整 ModKit 均未验收完成。**

## 原补丁的功能性迁移

| 功能 | 当前实现范围 | 尚需证明 |
|---|---|---|
| iSH JIT | ARM64 发射器、签名授权的 RW/RX 区域申请与返回 42 自检、调试器供区后备路径已编译进旧包 | 真机申请执行区成功，并实际执行 iSH 翻译代码 |
| JIT 设置入口 | Agent Tools 的 Linux Acceleration、区域大小、Debugger、JIT 状态与引导入口 | 状态与实际引擎一致 |
| 设备/混合 shell | App / Device / Hybrid 路由、异步环境探测与刷新、设备文件操作约束 | 环境标签与真实 shell 能力匹配 |
| TrollStore entitlement | 旧包主程序和全部扩展已 ad-hoc 签名且声明值核对通过 | 安装后的权限与 App Group 目录真实可用，不是声明即生效 |
| 权限系统 V2 | 授权模式、动作类别、风险分析与阻断规则已迁移 | 真机交互与调用行为 |
| 工具按需加载 | auto / onDemand / alwaysOn、load_tool_docs 及会话冻结 | 完整模型请求链路 |
| 模型优化 | 静态/动态提示、日期粒度、cache breakpoint 预算、图片回收迟滞、全局/模型开关与会话冻结 | 实际请求与会话行为 |
| 聊天功能 | 工具折叠、思考阅读、搜索和 shell 进度的功能性增量；保留官方页面基线 | 运行时与官方界面/本地化对照 |

不迁移旧补丁的 iOS 14 兼容层、部署目标回退或禁用 VAD 设置。旧包归档使用 Xcode 26.6 / iPhoneOS 26.5 SDK；对该 SDK 不支持的 iOS 27 fold/toolbar API 使用无操作后备，不声称 iOS 27 对应行为已保持一致。

## ModKit 集成范围

固定输入：`musnm/minis-mod-kit@ed1f10e5807918f3492157519a2ba228b8768e8b`。历史源码阶段报告：[modkit-integration.json](reports/51855475485/modkit-integration.json)。历史报告不改写。

| 模块 | 状态 |
|---|---|
| 03 host access | 宿主文件访问、工具分派及写操作确认入口已接入；真机未验证 |
| 05 reverse toolchain | 分析工具分派、iSH 运行路由与工具 rootfs 已接入；应用内执行未验证 |
| 07 persona injection | 注入实际模型请求站点；运行时未验证 |
| 08 browser scripts | 浏览器 document-start 脚本挂接与 JS 检查通过；真机未验证 |
| 09 relay/quota | 账号编辑、登录/额度客户端、系统信任与可选账号 pin 已接入；真机未验证 |
| 15 GitHub | 源码与实际工具分派已接入；真机未验证 |
| 16 terminal | 终端设置与 shell 调用钩子已接入；真机未验证 |
| 17 context window | 上下文窗口与压缩决策钩子已接入；模型会话未验证 |
| 10 cloud backup / 11 Live Activity | 沿用官方功能，不以重复实现替代 |
| 06 proxy | 部分：设置/CA 文件处理已接入；上游缺 HTTPS issuer，未实现 HTTPS 解密；转发/规则/CONNECT 未做运行检查 |
| 01 / 02 / 04 / 12 / 13 / 14 | 未集成，不把占位入口或文档计为完成 |

App 加密保护绕过、签名验证绕过、内核利用和信任缓存修改不在交付范围内。正常签名与非绕过功能继续保留。完整 ModKit 请求未完成。

## 服务商卡死

官方 Add Provider 视图和 sheet 层级通过源码一致性断言，没有用移动页面或改写本地化绕过问题。已补回供体的设置页局部导航订阅、异步接收导航目标和延后工具栏展示；异步设备环境探测保留。**尚不能确认卡死消失；当前首先阻塞在启动闪退。**
