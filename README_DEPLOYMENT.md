# InvoiceVision Windows 离线包

1. 将整个 ZIP 解压到本地可写目录，保留 `runtime` 和脚本的相对位置。
2. 双击 `InvoiceVision.bat`。运行时已包含 Python、桌面界面和 PP-OCRv6 权重，无需另装 Python 或下载模型。
3. 选择文件或文件夹后自动识别。文件夹会包含所有子目录。结果会追加，导出 Excel 前可逐页核对字段、表格和原文。

默认自动识别适合带文字的 PDF 和一般扫描件。小字模糊可试“精细识别”。PDF 能选中文字但复制后乱码、内容残缺时可用“强制 OCR”。

建议使用 Windows 10/11 x64。如双击无响应，在解压目录打开 PowerShell 查看启动错误。

```powershell
.\runtime\python.exe main.py
.\runtime\python.exe diagnose.py --ocr
```

若提示缺少 MSVCP 或 VCRUNTIME，请安装 Microsoft Visual C++ x64 运行库。请勿只移动启动脚本，或在 ZIP 预览窗口中直接运行。

所有识别在本机完成。Excel 含完整文件路径和识别原文，分享前请检查敏感信息。识别结果需要人工复核，本程序不验证发票真伪。
