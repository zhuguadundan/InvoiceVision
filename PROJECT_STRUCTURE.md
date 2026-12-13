# InvoiceVision 代码导航

| 文件 | 职责 |
| --- | --- |
| `launcher.c` | Windows 双击入口，启动相邻 runtime 目录中的 Python |
| `main.py`、`InvoiceVision.py`、`design.py` | 桌面界面与图标、拖放、后台批处理、进度、按页查看 |
| `MainAction.py` | `recognize(path)` 依次产生每页的 `Result`，处理 PDF 文字层、图像解码、模型缓存和方向 |
| `layout.py` | 文字框排序、有线表格网格定位、无框表格列对齐 |
| `OCRInvoice.py` | 发票字段提取、日期与价税校验 |
| `export.py` | Excel 汇总、表格、原文三个工作表 |
| `install.py`、`diagnose.py`、`package_builder.py` | 源码安装、本地推理自检、Windows 打包 |
| `tests/` | 合成中文样本、集成测试及新旧版基准 |

桌面端一次运行一个后台批次。模型按精度在进程中复用。调用方通过 `Result.error` 识别失败，通过 `Result.warnings` 查看需要复核的内容。所有财务金额在计算时使用 `Decimal`，编号和税号保留字符串。

旧版 `OfflineOCRInvoice`、`ocr_pdf_offline` 和 `ocr_images_offline` 的内部接口已替换。脚本集成请迁移至 `MainAction.recognize`，见 README。
