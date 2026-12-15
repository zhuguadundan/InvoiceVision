# InvoiceVision

**把中文发票和表格批量整理成 Excel，在 Windows 上离线运行。**

拖入发票 ZIP、PDF、扫描件或照片，核对购销双方、税额和商品明细，一次导出 Excel。识别和导出都在本机完成，票据不会上传。

[下载自解压包](https://github.com/zhuguadundan/InvoiceVision/releases/download/v3.1/InvoiceVision-win64-Extract.exe) · [下载 ZIP](https://github.com/zhuguadundan/InvoiceVision/releases/download/v3.1/InvoiceVision-win64.zip) · [v3.1 发布说明与校验值](https://github.com/zhuguadundan/InvoiceVision/releases/tag/v3.1)

![使用合成票据演示。第 1 页的两张票分别列为 1-1 和 1-2，底部显示跳过一张跨包重复票](docs/results.png)

## 下载与启动

适用于 **Windows 10 22H2 / Windows 11 x64**。建议预留 600 MB 磁盘空间。离线包内含 Python、Qt、VC++ 运行库和 PP-OCRv6 模型，无需另装 Office、Python 或显卡计算环境。

| 任选一个 | 大小 | 使用方法 |
| --- | ---: | --- |
| [自解压 EXE](https://github.com/zhuguadundan/InvoiceVision/releases/download/v3.1/InvoiceVision-win64-Extract.exe) | 90.5 MiB | 双击下载的文件，选择解压目录，无需安装 7-Zip |
| [ZIP 便携包](https://github.com/zhuguadundan/InvoiceVision/releases/download/v3.1/InvoiceVision-win64.zip) | 123.4 MiB | 在 Windows 资源管理器中右键选择“全部解压” |

解压完成后，打开 `InvoiceVision` 文件夹，双击 **`InvoiceVision.exe`**。请保留同级的 `runtime` 文件夹。GitHub 自动生成的 `Source code` 压缩包仅含源码。

从旧版本升级时，请解压到新目录。无需复制旧模型或配置文件。程序未签名，Windows 可能提示“未知发布者”。请核对下载来源和发布页的 SHA-256。启动遇到问题时请参阅[离线部署与自检](README_DEPLOYMENT.md)。

## v3.1 的发票处理

- **直接导入发票 ZIP**　支持包内 PDF 和一层内嵌 ZIP，单个文件上限 128 MiB。程序优先读取内嵌原票，忽略随附的报销 Excel。无需手动解压票据。
- **跳过重复票**　当前列表中通过 ZIP 导入的票据，只有 20 位发票号码和价税合计都相同才去重。单独导入的 PDF 和图片不参与跨包去重。要重跑同一批压缩包，请先清空列表。
- **拆分上下拼票**　同一页上的多张数电票可分别查看和导出。页码 `1-2` 表示第 1 页的第 2 张票。
- **核对商品明细**　识别换行商品名、规格型号和负数折扣行。对标准八列明细检查数量、单价、行金额及税额合计。遇到表头错列或数字粘连等问题时，OCR 会尝试重新识别，仍有疑点的记录会标记为“待核对”。

## 从文件到 Excel

1. **导入**　拖入文件或文件夹，支持发票 ZIP、PDF、PNG、JPEG、BMP、TIFF 和 WebP。选择文件夹会包含所有子目录，后续导入会追加到当前列表。
2. **核对**　点击左侧任一行，在右侧切换“发票字段”“表格”和“原文”。先处理“待核对”和“失败”的记录。缺少关键字段、文字置信度低或价税不一致时，程序会给出提示。
3. **导出**　点击“导出 Excel”，选择保存位置。汇总表中的金额以数值写入，发票号码和税号按文本保存，保留前导零和长号码。

| 工作表 | 内容 |
| --- | --- |
| 汇总 | 每页一行，拼票拆分后每张票一行。包含文件地址、页码、识别来源、核对提示和 11 个发票字段 |
| 表格 | 按文件、页码、表序号和行序号排列的单元格，便于查找多条明细 |
| 原文 | 按页保留逐行文字，便于回查未提取的内容 |

**分享工作簿前请检查文件路径和识别原文。** 两者都可能包含敏感信息。

<details>
<summary>查看导入界面</summary>

![InvoiceVision 导入界面，支持拖放文件和选择文件夹](docs/import.png)

</details>

## 选哪种识别模式？

| 文档情况 | 建议模式 | 处理方式 |
| --- | --- | --- |
| 电子发票、普通扫描件，或两者混在同一份 PDF 中 | 自动识别 | 逐页判断文字层是否可用，能直接取字就跳过 OCR |
| 扫描件字号小、明细密集 | 精细识别 | 提高扫描页渲染与文字检测分辨率，耗时会增加 |
| PDF 复制出来的文字乱码、漏字或顺序错误 | 强制 OCR | 忽略文字层，重新渲染页面并识别 |

图像识别使用 [RapidOCR](https://github.com/RapidAI/RapidOCR) 和 ONNX Runtime 在 CPU 上运行 [PP-OCRv6 small](https://github.com/PaddlePaddle/PaddleOCR) 检测与识别模型。程序会依据文字方向校正侧转、倒置和部分轻微倾斜的扫描页。

- **发票**　支持常见数电票和上下排列的增值税发票。提取开票公司、购买方、双方税号、发票号码、发票代码、日期、首个项目、不含税金额、税额及价税合计。多个项目请查看“表格”。
- **表格**　有框表格按线条定位单元格，无框表格按多行文字的对齐关系推断列。支持空单元格和共用同一横线区域的多条明细。
- **识别限制**　拼票拆分依赖上下排列且各自有清晰的“发票号码”和“价税合计”。左右拼票、合并表头、嵌套表格、手写、印章遮挡或严重透视变形都可能导致漏读和错列。即使状态显示“完成”，入账前仍需核对原件。程序不验证发票真伪。

## 性能与测试

v3.1 在 Windows x64 上通过 23 项自动化测试，覆盖离线 OCR、桌面批量导入、拼票拆分、跨包去重、明细校验和 Excel 回读。仓库中的测试票据和界面截图均使用合成数据。

在 Windows x64、Ryzen 7 8745HS 上，用六份合成发票分别生成图片和带文字层的 PDF。预热后各跑三轮，以下为每轮平均单页耗时的中位数，包括读取文件和提取字段，不含启动、界面渲染和 Excel 写入。

| 输入 | [v2.2](https://github.com/zhuguadundan/InvoiceVision/tree/v2.2) 快速模式 | v3.1 自动识别 | 提速 |
| --- | ---: | ---: | ---: |
| 4 张 PNG 与 2 张 JPEG | 3.363 秒/页 | 0.4305 秒/页 | 约 7.8 倍 |
| 2 份电子 PDF，共 6 页 | 3.486 秒/页 | 0.00511 秒/页 | 约 682 倍 |

v2.2 列沿用同机历史基准，v3.1 列为本次复测。电子 PDF 的提速主要来自直接读取文字层，扫描 PDF 仍需运行 OCR。两个版本的模型规模与预处理流程不同。旧版使用 PaddleOCR 3.1.1、PaddlePaddle 3.1.1、PaddleX 3.1.3 和本机缓存的 PP-OCRv5 server 模型。

两组输入均按开票公司、号码、日期、价税合计和首个项目各计一分，金额按数值比较。每组匹配数由 20/30 提高到 30/30。样本用于开发和回归测试，结果不能推算真实票据的准确率。

## 从源码运行

开发环境建议使用 Windows x64、Python 3.12 和 [uv](https://docs.astral.sh/uv/)。在仓库根目录执行以下命令。

```powershell
uv venv --python 3.12
uv pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

首次安装依赖需要联网。也可以在带 pip 的 Python 3.12 虚拟环境中运行 `python install.py`。RapidOCR 安装包内置模型权重。

### Python 调用

```python
from MainAction import recognize
from export import export_excel

results = list(recognize("发票.zip"))
for result in results:
    print(result.path.name, result.page_label, result.kind, result.status)
export_excel("识别结果.xlsx", results)
```

`recognize()` 每次处理一个输入文件。它会在单个 ZIP 内去重，多个 ZIP 之间的去重由桌面端维护。

从旧版接口迁移的开发者请参阅[代码导航](PROJECT_STRUCTURE.md)。

### 自检、测试和打包

```powershell
.\.venv\Scripts\python.exe diagnose.py --ocr
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests/benchmark.py
.\.venv\Scripts\python.exe package_builder.py
```

- **基准复测**　使用同一台电脑和微软雅黑字体。在配置好模型的 v2.2 仓库根目录，用旧版 Python 环境运行新版 `tests/benchmark.py` 的绝对路径并追加 `--legacy`。
- **构建要求**　构建机需联网，安装 uv、Visual Studio 2022 Build Tools（MSVC x64、Windows SDK）和上述 Python 依赖。脚本校验嵌入版 Python 3.12.10，在隔离的环境变量下用包内解释器运行自检及测试，再输出 `dist/InvoiceVision-win64.zip`。安装带 SFX 模块的 7-Zip 后还会生成自解压包。

## 许可

仓库代码采用 [Apache-2.0](LICENSE)。模型与第三方组件各有许可条款，重新分发时请核查 PyQt5、PyMuPDF、7-Zip 等组件的许可要求。
