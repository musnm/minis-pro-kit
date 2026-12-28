# 构建本分支的可编辑 iOS 源码

此分支已经提交合并后的 `src/ios`、Xcode 工程、官方依赖构建脚本及许可证。后续修改直接改源码，不再靠重复套用旧补丁。

## 1. 环境与配置

使用 Apple Silicon Mac、Xcode 26.3（历史模拟器验收环境）或满足项目 API 的 Xcode，以及 Python 3、Homebrew、Go 1.26。生产应用部署目标保留 iOS 16；上游 UI 测试目标有单独部署版本。

```sh
git clone --branch source-openminis-116 --recurse-submodules https://github.com/musnm/minis-pro-kit.git
cd minis-pro-kit
export DEVELOPER_DIR=/Applications/Xcode_26.3.app/Contents/Developer
xcodebuild -downloadComponent MetalToolchain
brew install ninja llvm lld libarchive pkg-config go
python3 -m venv .venv
. .venv/bin/activate
pip install meson
cp src/ios/Configs/ProviderCustomization.xcconfig.example src/ios/Configs/ProviderCustomization.xcconfig
```

配置模板不包含用户 API Key；按需要自行填写，勿提交凭据。先阅读上游 [BUILDING.md](BUILDING.md) 的配置和依赖说明；本页的分支与固定版本覆盖其克隆示例。

## 2. 准备 iSH 源码与原生依赖

`deps/ish` 和 `deps/proot` 保留官方的 Git submodule pin；不要改为无版本的最新版。首次初始化后，给 iSH 应用一次已经入库的补丁，并使用同一份已用于 CI 的编译器/LLD 配置脚本：

```sh
git submodule update --init --recursive
# 此补丁只对干净的固定版本执行一次；已经应用则不要重复应用。
git -C deps/ish apply --check "$PWD/ish-jit.patch"
git -C deps/ish apply "$PWD/ish-jit.patch"
python3 source-build/prepare_ish_ci.py --upstream .
export PATH="$(brew --prefix llvm)/bin:$(brew --prefix lld)/bin:$PATH"
export CC="$(xcrun --find clang)"
export PKG_CONFIG_PATH="$(brew --prefix libarchive)/lib/pkgconfig"
export GOEXPERIMENT=nojsonv2
export ISH_JIT=1
bash deps/build_lame.sh
bash deps/build_ffmpeg.sh
bash deps/build_ish.sh release
```

Rootfs 转换器是 macOS **宿主**工具，不能继承 iOS/LLVM 交叉编译参数。普通 Alpine rootfs 可先用上游脚本构建：

```sh
env -u CFLAGS -u CXXFLAGS -u CPPFLAGS -u LDFLAGS \
  -u IPHONEOS_DEPLOYMENT_TARGET \
  PATH="$VIRTUAL_ENV/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin" \
  CC="$(xcrun --sdk macosx --find clang)" \
  CXX="$(xcrun --sdk macosx --find clang++)" \
  SDKROOT="$(xcrun --sdk macosx --show-sdk-path)" \
  bash deps/prepare_alpine_rootfs.sh
bash deps/build_rclone_ios.sh
```

### 归档所含的分析工具 rootfs

普通 Alpine 不包含此前归档捆绑的 radare2/binutils/LLVM/sqlite 等分析工具。相应构建源码已保存为 `source-build/prepare_reverse_tools.py` 和 `.sh`，不是从 IPA 取回二进制。

在支持 ARM64 Linux 容器的 Docker 环境先生成工具 rootfs：

```sh
python3 source-build/prepare_reverse_tools.py --upstream . --build-tar /tmp/reverse-rootfs.tar --report-dir /tmp/reverse-build-report
```

再把该 tar 传给 Mac，按上面的宿主环境隔离方式运行转换器，替换普通 rootfs：

```sh
env -u CFLAGS -u CXXFLAGS -u CPPFLAGS -u LDFLAGS \
  -u IPHONEOS_DEPLOYMENT_TARGET \
  PATH="$VIRTUAL_ENV/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin" \
  CC="$(xcrun --sdk macosx --find clang)" \
  CXX="$(xcrun --sdk macosx --find clang++)" \
  SDKROOT="$(xcrun --sdk macosx --show-sdk-path)" \
  python3 source-build/prepare_reverse_tools.py --upstream . --input-tar /tmp/reverse-rootfs.tar
```

已编译 `.a`、XCFramework 和 rootfs 属于可重建依赖，不放进 Git。工具源码/下载版本由依赖脚本记录；`source-build/provenance.json` 记录历史验证的固定输入。

## 3. 构建当前工作树

```sh
open src/ios/Minis.xcodeproj
# 或只做未签名设备归档：
xcodebuild -project src/ios/Minis.xcodeproj -scheme Minis \
  -configuration Release -destination 'generic/platform=iOS' \
  -archivePath /tmp/Minis.xcarchive archive \
  CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO CODE_SIGN_IDENTITY=''
```

设备安装需要自己的正常开发签名、Team 和合法授权的 entitlement；上面的未签名归档不能直接安装，也不证明真机运行。不要为绕过签名添加私有 entitlement。

模拟器必须重建相应 Simulator 架构依赖，不能链接 device `.a`/framework；参考 `clean116-runtime.yml` 中现有的隔离准备过程。该历史工作流重新获取固定的 source artifact，不会自动包含你在此源码分支里的新修改，勿把旧 run 当作新改动的测试结果。

## 4. 修改后的针对性检查

现有检查脚本可针对当前源码执行。例如在 Mac 上验证空思维持久化/迁移：

```sh
python3 clean116/check_persona_defaults.py .
```

历史已经通过的 UI 与设备归档见 [README.md](README.md)。本次源码发布只验证已审阅源码的展开、许可证保留和 Git 存储，未为这个新分支另跑一遍完整原生编译；不把源码发布称作额外一次编译或真机验收。
