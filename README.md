# WatchOpen

把 macOS USB 配件定位实验包装成一个本地按钮面板。

由 [AureliaZhang](https://github.com/AureliaZhang) 二次开发，基于
[aur3l14no/accessory-location](https://github.com/aur3l14no/accessory-location)。
协议与认证工作来自原项目及其参考资料；本项目增加 Mac 启动入口、中文按钮面板、
本地身份导入、会话时限、进程清理和人工恢复确认。

**GPL-3.0-only · 实验性项目 · 不附带身份私钥或证书。**

## 使用

1. 下载源码包，解压整个 `watchopen` 文件夹，在 Mac 上双击 **WatchOpen.app**。
   首次自动下载固定版本的 uv、Python 3.12 和锁定依赖，随后打开本机浏览器面板。
   保留启动终端；备用入口是 `打开WatchOpen.command`。
2. 在面板选择自行取得的 `certificate.p7b` 和 `identity.pk8`，点击 **本地导入身份**。
   文件只传给同一台 Mac 上的面板，保存权限为目录 0700、文件 0600。
3. 用 USB 数据线连接、解锁 iPhone，在 Finder 和手机上完成“信任”，点击 **检查 USB**。
4. 在地图确认真实位置，再点击 **开始定位实验**。默认实验坐标为
   `22.3193, 114.1694`（WGS-84），最长 10 分钟。可在运行前修改 `config.json` 的坐标。
5. 打开手机地图请求当前位置，实际检查蓝点。若没有更新，保持发送，关闭定位服务
   约 10 秒再开启，然后再次请求当前位置。
6. 点击 **停止定位**，等待进程结束，断开 USB，实际确认地图回到真实位置。
   面板结果勾选记录来自使用者观察，程序不会自动读取手机位置或健康 App 设置。

首次准备需要联网。发送与认证进程通过 macOS sandbox-exec 禁止 IP 网络；
面板只监听本机回环地址，USB 使用本地 Unix socket，不调用 AnyGo 云端。

## 身份与使用边界

需要设备接受的 MFi-v3 配件身份：DER PKCS#7 容器和匹配的未加密 DER PKCS#8 P-256 私钥。
自签名身份可用于本地测试，不能证明 iPhone 信任它。本地格式/匹配验证和设备认证是两步。

上游提供针对 DiPlay v0.2.7 公开预览 APK 的可选导入工具和
[来源说明](vendor/accessory-location/docs/authentication.md)。实验身份不属于本项目 GPL 源码；
本项目不再分发 APK、证书或私钥。请自行核对取得、使用身份材料的许可。
导入工具不安装或执行 APK，运行中的认证完全本地完成。

本工具不会自动修改健康 App 设置。相关功能受设备、系统、地区和个人条件影响；
健康 App 设置应按实际情况填写。一次地图变化或设置成功不代表永久有效、Apple 认证或医疗效果。

## 开发与测试

```sh
uv sync --project vendor/accessory-location --locked --python 3.12
uv run --project vendor/accessory-location --no-sync python -m pytest \
  vendor/accessory-location/tests tests -o asyncio_mode=auto
```

当前版本的 64 项本地模拟测试通过。测试使用临时合成身份、本机模拟连接和自建进程，不连接真实 iPhone。
Mac sandbox、Finder 启动和位置采纳仍需实际设备验证。

```sh
# 创建排除身份、运行记录、缓存和下载内容的源码发布包。
python3 scripts/package-release.py
```

## 来源与许可

感谢 [LINUX DO 社区](https://linux.do/) 的分享与交流。

- [第三方来源和署名](THIRD_PARTY_NOTICES.md)
- [本项目修改记录](MODIFICATIONS.md)
- [原项目修改记录](vendor/accessory-location/WATCHOPEN-CHANGES.md)
- [完整 GPL-3.0 许可证](LICENSE)

Copyright (C) 2026 AureliaZhang and WatchOpen contributors，仅适用于本项目新增部分。
原项目及依赖保留各自署名和许可。本软件按现状提供，无保证。可按 GPL-3.0-only
复制、修改和再分发，保留许可证、署名、修改说明，并提供相应源码。
