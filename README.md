# 历史模拟器：戈尔巴乔夫时代 · Demo

原作及研发团队为 **“在马克思主义旗帜下”编译组**。署名见[游戏首页页脚](frontend/index.html#L38)和原 macOS 安装镜像中的《安装说明》。

**本人仅获授权发布此 Demo，原作著作权归原权利人所有。** GitHub 账号与提交记录仅标识上传者。本次发布未授予第三方转载、再分发或商用许可。

## 下载完整 Demo

**[下载 Windows 10/11 x64 完整包（ZIP，约 1.64 GB）](https://github.com/shqiponja-e-maleves/gorbachev-era-demo/releases/download/v3.2.2026.06-win64-demo/Gorbachev-Era-Demo-3.2.2026.06-Windows-x64.zip)** · [查看发布说明](https://github.com/shqiponja-e-maleves/gorbachev-era-demo/releases/tag/v3.2.2026.06-win64-demo)

1. 下载上面的完整包。GitHub 的 **Code → Download ZIP** 和自动生成的 **Source code** 压缩包只包含源码。
2. 完整解压，保留文件夹结构。包内共 687 个文件，包括启动器、Python 运行库、主剧本、参考资料、图片和 81 个 MP3 文件。解压后约占用 1.92 GB。
3. 双击 `HistorySimulator.exe`。需要 .NET Framework 4.6.2 或更高版本及 Microsoft Edge WebView2 Runtime。
4. 按游戏提示在「通道设置」中填写自己的模型服务凭据。联网推演可能产生费用，请勿向他人提供密钥或个人数据目录。

<details>
<summary>文件校验</summary>

完整包共 1,635,241,114 字节。可在下载目录运行以下 PowerShell 命令查看 SHA-256。

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\Gorbachev-Era-Demo-3.2.2026.06-Windows-x64.zip'
```

```text
62a44e0ed7a6436e99a4fbe6ba5cce57b188695a68730f243e83e3601abb4101
```

</details>

## 版本与范围

基于 3.2.2026.06 的 Windows 适配源码。通过月度批示、会议和档案回顾模拟政治经济决策。游戏结果仅供体验，不代表真实历史或可靠预测。

- `backend/` 包含 Python 引擎、校验、存档、模型通道和本地 HTTP 服务。`secrets.py` 是配置读写代码，仓库不含账号配置。
- `frontend/` 与 `windows-shell.html` 包含前端和启动页。保留原作署名与素材索引。
- `scripts/structured/` 包含规则、日历、参数、投影协议及测试样例。

## 从源码运行

先将上方完整 Demo 解压到独立工作目录，保留其中的 `scripts/` 和 `frontend/assets/`，再用仓库源码覆盖对应文件。

在该目录中用 Python 3.12 运行 `python -m backend.server --port 8765`，按输出的回环地址访问。建议用环境变量 `USSR_STATE_ROOT` 指向独立空目录，避免测试时使用日常存档。模型凭据仅在本地配置，联网推演可能产生服务费用。

本地引擎曾连续验证 491 个月，期间在第 335 月后从同一局续跑。之后修复了跨月复用旧终局评估的问题，补丁做了独立回归。在线模型尚未实测。
