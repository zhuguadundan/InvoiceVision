# InvoiceVision Windows 离线版

适用于 Windows 10 22H2 和 Windows 11 的 x64 桌面环境，建议保留 600 MB 可用空间。请确保 Windows 可以显示简体中文。无需另装 Python、Office、VC++ 运行库、显卡驱动开发套件或 OCR 模型。

## 首次运行

任选一个包即可。ZIP 请右键选择“全部解压”。文件名以 `-Extract.exe` 结尾的自解压包可直接双击并选择解压位置，不需要安装 7-Zip。建议解压到一个新的本地短路径，避免与旧版混用。

打开解压后的 `InvoiceVision` 文件夹，双击 **InvoiceVision.exe**。程序从同级 `runtime` 加载组件。请勿单独移动 EXE，也不要在压缩包预览中运行。桌面快捷方式应指向解压后的 EXE。

程序没有数字签名，Windows 可能显示未知发布者提示。请核对文件来源。公司设备上的应用管控可能限制启动。

## 操作

拖入 PDF、图片、发票 ZIP 或文件夹后开始识别。文件夹包含所有子目录。连续导入会追加结果，选择任意一行即可查看发票字段、表格和原文。

发票 ZIP 可包含 PDF 和一层内嵌 ZIP，单个成员上限 128 MiB。优先读取内嵌原票，忽略报销明细 Excel。当前列表中通过 ZIP 导入的发票，20 位发票号码和价税合计都相同才去重。要重新识别同一压缩包，请先清空列表。单独导入的 PDF 不参与跨包去重。

上下拼版的数电票按发票号码和价税合计位置拆分。页码“1-2”表示第 1 页的第 2 张票。请核对票数、折扣明细及税额，尤其是使用强制 OCR 时。

默认自动识别。小字模糊时可试“精细识别”。如果 PDF 可以选中文字但复制后乱码或残缺，请使用“强制 OCR”。

识别在本机完成。导出的 Excel 含文件路径和识别原文，分享前请检查敏感信息。入账前请核对原件，本程序不验证发票真伪。

## 启动自检

如启动异常，先确认完整解压。在 `InvoiceVision.exe` 所在目录打开 PowerShell，运行以下命令查看诊断结果。

```powershell
.\runtime\python.exe -I -B .\runtime\diagnose.py --ocr
.\runtime\python.exe -I -B .\runtime\main.py
```

自解压包使用 7-Zip 的 SFX 模块，许可证见包内 `7-Zip-LICENSE.txt`，源码可从 [7-Zip 官网](https://www.7-zip.org/download.html) 获取。
