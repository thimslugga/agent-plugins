from __future__ import annotations

import importlib.util
import shutil
import sys
from extractor.config import PYTHON_DEPENDENCIES, HTML_EXTENSIONS


def macos_pdfkit_available() -> bool:
    """PDFKit is a no-install fallback for text-layer PDFs on macOS."""
    return sys.platform == "darwin" and bool(shutil.which("swift"))


DEPENDENCY_GROUPS = [
    {
        "label": "PPTX / PPTM",
        "modules": [],
        "system": [],
        "note": "The standard-library parser preserves slide numbers and speaker notes",
    },
    {
        "label": "PDF (text layer)",
        "modules": ["PyPDF2", "pdfminer"],
        "system": ["pdftotext"],
        "any_tool_suffices": True,
        "note": "Requires pdftotext, PyPDF2, pdfminer, or macOS PDFKit",
    },
    {
        "label": "PDF (tables, equations, or code)",
        "modules": ["docling"],
        "system": [],
        "note": "Optional for --mode technical. Falls back to text extraction.",
    },
    {
        "label": "Scanned PDF OCR",
        "modules": [],
        "system": ["ocrmypdf", "pdftotext"],
        "note": "OCR is optional and runs only when text density is low",
    },
    {
        "label": "EPUB",
        "modules": ["ebooklib", "bs4"],
        "system": [],
        "note": "Falls back to the standard-library ZIP/HTML parser",
    },
    {
        "label": "DOCX",
        "modules": ["docx"],
        "system": [],
        "note": "The standard-library parser preserves document order, tables, footnotes, and image placeholders. python-docx provides a fallback.",
    },
    {
        "label": "HTML",
        "modules": ["bs4"],
        "system": [],
        "note": "Falls back to html.parser in the standard library",
    },
    {
        "label": "RTF",
        "modules": ["striprtf"],
        "system": [],
        "note": "Falls back to basic markup cleanup",
    },
    {
        "label": "MOBI / AZW / AZW3",
        "modules": [],
        "system": ["ebook-convert"],
        "required": True,
        "note": "These formats require Calibre ebook-convert",
    },
]


def python_module_available(module_name: str) -> bool:
    return importlib.util.find_spec(module_name) is not None


def missing_python_packages(module_names: list[str]) -> list[str]:
    return [PYTHON_DEPENDENCIES[name] for name in module_names if not python_module_available(name)]


def normalize_install_mode(argv: list[str]) -> str:
    """Retain CLI compatibility while making disabled installation requests explicit."""
    return "requested-but-disabled" if "--install-missing" in argv else "no"


def report_missing(feature: str, module_names: list[str], fallback: str | None) -> None:
    packages = missing_python_packages(module_names)
    if not packages:
        return
    message = f"{feature} is missing optional packages: {', '.join(packages)}."
    if fallback:
        message += f" Fallback: {fallback}."
    else:
        message += " No fallback is available."
    message += " Optional packages can be installed separately in an isolated environment."
    print(message)


def prepare_dependencies(ext: str, extraction_mode: str, install_mode: str) -> None:
    """Report optional capabilities without installing packages or changing the system."""
    if ext == ".pdf" and extraction_mode == "technical":
        report_missing("Technical PDF extraction", ["docling"], "PDF text extraction")
    if ext == ".pdf" and not shutil.which("pdftotext"):
        fallback = "macOS PDFKit for readable text layers" if macos_pdfkit_available() else "an available PDF text parser"
        report_missing("PDF text extraction", ["PyPDF2", "pdfminer"], fallback)
    if ext == ".epub":
        report_missing("EPUB extraction", ["ebooklib", "bs4"], "standard-library ZIP/HTML parser")
    if ext in HTML_EXTENSIONS:
        report_missing("HTML extraction", ["bs4"], "standard-library HTML parser")
    if ext == ".docx":
        report_missing("DOCX extraction", ["docx"], "standard-library ZIP/XML parser")
    if ext == ".rtf":
        report_missing("RTF extraction", ["striprtf"], "basic markup cleanup")


def run_dependency_check() -> int:
    """Report local capabilities only; never download, install, or modify the environment."""
    print("learn-from-resources dependency check (read-only)\n")
    native_pdfkit = macos_pdfkit_available()
    if native_pdfkit:
        print("  macOS PDFKit\n      ✓ system: Swift + PDFKit for PDF text layers\n")
    missing_python: list[str] = []
    missing_system: list[str] = []
    for group in DEPENDENCY_GROUPS:
        print(f"  {group['label']}")
        modules = group["modules"]
        system = group["system"]
        available_modules = [name for name in modules if python_module_available(name)]
        available_system = [name for name in system if shutil.which(name)]
        for name in modules:
            package = PYTHON_DEPENDENCIES.get(name, name)
            print(f"      {'✓' if name in available_modules else '✗'} python: {package}")
            if name not in available_modules:
                missing_python.append(package)
        for name in system:
            print(f"      {'✓' if name in available_system else '✗'} system: {name}")
            if name not in available_system:
                missing_system.append(name)
        if group.get("label") == "PDF (text layer)" and native_pdfkit:
            ready = True
        elif group.get("any_tool_suffices"):
            ready = bool(available_modules or available_system)
        elif modules and system:
            ready = bool(available_modules) and bool(available_system)
        else:
            ready = bool(available_modules) if modules else bool(available_system) if system else True
        if ready:
            status = "Available"
        elif group.get("required"):
            status = "Missing required tool"
        else:
            status = "Optional tools missing"
        print(f"      → {status}: {group['note']}\n")
    if missing_python or missing_system:
        if native_pdfkit:
            print("macOS PDFKit can extract text-layer PDFs. Install additional tools separately for other capabilities as needed.")
        else:
            print("Install optional tools separately for the formats you need.")
    else:
        print("All optional tools are available.")
    return 0
