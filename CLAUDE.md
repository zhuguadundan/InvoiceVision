# InvoiceVision development

This Windows desktop app processes Chinese invoices and tables offline. Keep the UI and diagnostics localized, support Unicode paths, and avoid persisting intermediate page images or logging document contents. See [README](README.md) for commands and [the module map](PROJECT_STRUCTURE.md) for responsibilities.

Use Python 3.12 x64 and the pinned packages in `requirements.txt`. The RapidOCR wheel bundles PP-OCRv6. Runtime model downloads are disabled by explicit local paths. Load ONNX Runtime before starting Qt workers on Windows.

Run `python -m unittest discover -s tests -v` for regression coverage and `python tests/benchmark.py` for synthetic measurements. Use `python package_builder.py` to build an embeddable Windows package. Test extraction into a fresh directory and run the included diagnostics before distribution.
