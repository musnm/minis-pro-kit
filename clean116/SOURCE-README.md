# Minis — OpenMinis 1.16 可编辑源码

这是基于官方 OpenMinis 1.16 的社区修改工程，不是官方发行版。**此分支直接保存完整应用源码和 Xcode 工程，不需要从 IPA 提取源码，也不需要先应用 23 MB 的旧补丁。**

- 源码分支：[`source-openminis-116`](https://github.com/musnm/minis-pro-kit/tree/source-openminis-116)
- Xcode 工程：[src/ios/Minis.xcodeproj](src/ios/Minis.xcodeproj)
- 设置与导航：[src/ios/Views/Settings](src/ios/Views/Settings)
- 合并的扩展功能：[src/ios/iSH/Terminal/ModKit](src/ios/iSH/Terminal/ModKit)
- 开发与构建：[BUILDING-EDITABLE.md](BUILDING-EDITABLE.md)
- 来源锁定：[source-build/provenance.json](source-build/provenance.json)
- 原始上游说明：[README.upstream.md](README.upstream.md)、[BUILDING.md](BUILDING.md)
- 原补丁/CI 分支：[`clean-rebuild-openminis-116`](https://github.com/musnm/minis-pro-kit/tree/clean-rebuild-openminis-116)，历史保留，不覆盖。

## 克隆并修改

```sh
git clone --branch source-openminis-116 --recurse-submodules https://github.com/musnm/minis-pro-kit.git
cd minis-pro-kit
# 用编辑器直接修改 src/ios 下的源码。
# 首次编译前，按 BUILDING-EDITABLE.md 构建未入库的原生依赖。
open src/ios/Minis.xcodeproj
```

源码分支是已合并后的工程：**不要再次应用 `ios-only.patch`，不要重跑旧的源码拼装流程覆盖自己的修改。** `clean116/` 中的脚本保留用于来源追踪和针对性检查；现有历史 CI 仍可能重新拼装固定输入，并不自动构建此分支的后续修改。后续开发按此分支的构建说明直接构建当前工作树。

## 已核实的结果与限制

- 真实 Swift 行为检查 [52163074916](https://github.com/musnm/minis-pro-kit/actions/runs/52163074916)：空思维默认值、无自动尾注、旧内置数据迁移、自定义数据持久化/删除、27 个设置根路由契约、临时宿主文件授权操作与上下文解析通过。
- 真实模拟器 UI 检查 [52204234092](https://github.com/musnm/minis-pro-kit/actions/runs/52204234092)：**3 项测试、0 失败**；覆盖服务商新增/保存/持久化，以及两轮设置进入返回、行隔离、空思维页面。已核对测试 Git blob `400782947d587b6b37d80267560c6c3303a8e5e7` 与此源码的对应实现。先前交接中称该结果“仅服务商测试”不准确。
- 设备 Release 归档 [52163529011](https://github.com/musnm/minis-pro-kit/actions/runs/52163529011) 和原样打包 [52286930446](https://github.com/musnm/minis-pro-kit/actions/runs/52286930446) 成功。打包来源、架构及校验和见 [reports/52286930446](reports/52286930446)。
- 该包是 **unsigned / device-validation-pending**。模拟器通过不代表真机可用；正常签名安装、真机启动、JIT、真实宿主权限和真实网络/模型会话尚未验收。此前启动闪退包已撤回，不能作为成品。
- 不是所有需求都已实现。具体缺失/部分实现/受限/待验收项见 [FEATURES.md](FEATURES.md)；HTTPS 叶证书签发未实现，若干模块未集成。不包含脱壳、签名校验绕过、trust-cache 修改或内核利用实现。

此发布只把已有可编辑源码、构建输入与证据永久存进 Git，不新增应用功能，也不声称完成全部功能/真机验收。源码树不包含构建机器的 DerivedData、已编译依赖、个人配置、签名证书或 IPA。

## 许可证与上游

沿用上游 [GPLv3 LICENSE](LICENSE)，保留 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) 和源码中的版权声明。ModKit 的许可证声明保存在 [source-build/LICENSE.modkit](source-build/LICENSE.modkit)。固定输入为官方 `OpenMinis/OpenMinis@91901db77349579890c2449d607a19e93caf5274`、Pro 补丁 `3173270152/minis-ci-build@3266dc7d4694096aff518da1ef3d5dbb91a99408`、ModKit `musnm/minis-mod-kit@ed1f10e5807918f3492157519a2ba228b8768e8b`；完整元数据见来源文件。产品身份保持 Minis。
