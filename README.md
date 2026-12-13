# InvoiceVision

Windows 离线中文发票与表格识别工具。支持 PDF、PNG、JPEG、BMP、TIFF 和 WebP，可多选或递归处理文件夹。识别和导出都在本机完成，无需云端账号。

## 使用

使用 Windows 10 22H2 / 11 x64 离线包时，完整解压后双击 `InvoiceVision.exe`。Python、VC++ 运行库、Qt 和 OCR 权重已随包提供。详见[部署说明](README_DEPLOYMENT.md)。

源码运行建议使用 Windows 10/11 x64、Python 3.12 和 [uv](https://docs.astral.sh/uv/)。

```powershell
uv venv --python 3.12
uv pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

也可以在带 pip 的 Python 3.12 虚拟环境里运行 `python install.py` 和 `python InvoiceVision.py`。首次安装需要下载依赖，RapidOCR 3.10.1 的安装包已包含 PP-OCRv6 small 检测与识别权重。无需旧版的 models 目录、PaddlePaddle 或 offline_config.json。

1. 拖入或选择文件、文件夹后开始识别。文件夹会包含所有子目录。重复导入会追加到当前列表，停止操作在当前页结束后生效。
2. 在左侧选择一页，右侧可以核对字段、表格和原文。缺失关键字段、低置信度文字、价税不一致和读取失败会显示提示。
3. 点击“导出 Excel”。汇总表保留文件路径、页码、来源和核对提示。表格按文件、页码、表序号、行序号展开，原文按行保存。编号和税号保持文本格式，金额为数值。

| 模式 | 处理方式 |
| --- | --- |
| 自动识别 | 逐页读取可用的 PDF 文字层。扫描件、无效编码或只有少量文字覆盖大图时使用本地 OCR |
| 精细识别 | 保留 PDF 文字直读，提高扫描页渲染与检测分辨率，适合密集小字 |
| 强制 OCR | 忽略 PDF 文字层，适合复制出错或文字层不完整的页面 |

## 识别范围

- [PP-OCRv6](https://github.com/PaddlePaddle/PaddleOCR) 通过 [RapidOCR](https://github.com/RapidAI/RapidOCR) 和 ONNX Runtime 在 CPU 推理。模型按需加载和复用。根据文字方向和角度校正扫描件，PDF 页面在内存中处理。
- 发票提取开票公司、购买方、双方税号、发票号码、代码、日期、首个项目、不含税金额、税额和价税合计。支持常见数电票与上下排列的增值税发票，保留千分位金额的数值和红字负数。明细见表格。
- 表格使用线条与文本框定位单元格。没有网格时按多行对齐关系推断列。支持空列、同一水平区域的多条明细和多页 PDF。
- 每页按一张发票解析。多张拼票、复杂合并表头、嵌套表格、严重透视变形、手写或印章遮挡可能导致错行或误读。低置信度提示不能覆盖所有错误。入账前请核对原件，本工具不鉴定真伪。

## 本机基准

Windows x64、Ryzen 7 8745HS、CPU 推理。六张自建发票各生成一份图片和带文字层的 PDF 页面。预热后分组各跑三轮，取每轮每页耗时的中位数。包括文件读取和字段提取，不含冷启动、界面和 Excel 写入。

| 输入 | 原版 7a0e02b | 当前版自动识别 | 加速比 | 五项字段完全匹配 |
| --- | ---: | ---: | ---: | ---: |
| 图片（4 PNG、2 JPEG） | 3.363 秒/页 | 0.364 秒/页 | 9.2 倍 | 20/30 → 30/30 |
| 电子 PDF（2 文件、6 页） | 3.486 秒/页 | 0.00424 秒/页 | 约 823 倍 | 20/30 → 30/30 |

原版配置指向本机已缓存的 PP-OCRv5 server 与方向模型，使用 PaddleOCR 3.1.1、PaddlePaddle 3.1.1、PaddleX 3.1.3 的快速模式。原版代码实际调用默认的 server 组合，包含页面方向与展平处理。新版采用不同的模型规模和处理流程。以上比较衡量整个程序，电子 PDF 的提速主要来自跳过 OCR。扫描 PDF 仍需 OCR。

按开票公司、号码、日期、价税合计、首个项目各计一分，金额按数值比较。原版各项命中 0、6、6、3、5 次，新版各 6 次。公司名称多出标签也算错。表格回归样本为有框、无框各一份，分别测试 PDF 和图片，每份 4 行 4 列，含一个空格位。合成数据用于开发和回归，不是独立的真实业务评测。

## 测试和构建

```powershell
.\.venv\Scripts\python.exe diagnose.py --ocr
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tests/benchmark.py
.\.venv\Scripts\python.exe package_builder.py
```

复测旧版时，在已配置好模型的旧版仓库根目录使用其 Python 运行新版 `tests/benchmark.py` 的绝对路径并追加 `--legacy`。两边使用同一台电脑和微软雅黑字体。测试文件在临时目录生成。

打包机需联网并安装 uv、Visual Studio 2022 Build Tools（MSVC x64、Windows SDK）及上述 Python 依赖。脚本编译静态链接的启动器，下载并校验 Python 3.12.10 x64 嵌入版，将可再发行的 VC++ 库放在解释器目录中。只保留需要的 Qt 模块，省略 PDF 版面模型、视频和 AVIF 编解码器。

脚本用包内解释器和隔离的环境变量执行 OCR 自检与完整测试，通过后生成 `dist/InvoiceVision-win64.zip`。若构建机装有含 SFX 模块的 7-Zip，还会生成 `dist/InvoiceVision-win64-Extract.exe`。两者均不含工作目录里的票据和测试文件。启动器和自解压程序未签名。

## Python 集成

```python
from MainAction import recognize
from export import export_excel

pages = list(recognize("发票.pdf"))
for page in pages:
    print(page.page, page.kind, page.status)
export_excel("识别结果.xlsx", pages)
```

见[代码导航与旧接口迁移](PROJECT_STRUCTURE.md)。仓库代码采用 [Apache-2.0](LICENSE)。模型和依赖各有许可条款，分发打包程序前请核查 PyQt5、PyMuPDF 等第三方许可。
