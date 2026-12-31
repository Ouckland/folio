import platform
import sys
from pathlib import Path


SUPPORTED_SUFFIXES = {".pdf", ".docx", ".txt", ".md", ".markdown"}


class HardeningError(Exception):
    pass


def validate_authorized_root(input_root):
    root = Path(input_root).expanduser()
    if root.is_symlink():
        raise HardeningError("Input root cannot be a symbolic link.")
    if not root.exists():
        raise HardeningError(f"Input root does not exist: {root}")
    if not root.is_dir():
        raise HardeningError(f"Input root is not a directory: {root}")
    resolved = root.resolve()
    return resolved


def validate_output_target(output_path, input_root=None):
    output_raw = Path(output_path).expanduser()
    if output_raw.is_symlink():
        raise HardeningError("Output target cannot be a symbolic link.")
    output = output_raw.resolve()
    if output.exists() and output.is_dir():
        raise HardeningError("Output target is a directory.")
    if input_root:
        root = validate_authorized_root(input_root)
        try:
            output.relative_to(root)
            if output.exists() and output.suffix.lower() in SUPPORTED_SUFFIXES:
                raise HardeningError(
                    "Output target would overwrite a supported source document."
                )
        except ValueError:
            pass
    return output


def host_environment_report():
    modules = {}
    for name in ("jsonschema", "pypdf", "docx", "pytest"):
        try:
            module = __import__(name)
            modules[name] = getattr(module, "__version__", "available")
        except ImportError:
            modules[name] = "missing"
    return {
        "python": sys.version.split()[0],
        "python_supported": sys.version_info >= (3, 10),
        "platform": platform.platform(),
        "system": platform.system(),
        "machine": platform.machine(),
        "modules": modules,
    }


def validate_host_environment():
    report = host_environment_report()
    missing = [
        name
        for name, value in report["modules"].items()
        if value == "missing" and name in {"jsonschema", "pypdf", "docx"}
    ]
    if not report["python_supported"]:
        raise HardeningError("Python 3.10 or newer is required.")
    if missing:
        raise HardeningError(
            "Required modules are missing: " + ", ".join(missing)
        )
    return report
