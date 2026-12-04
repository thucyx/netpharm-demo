"""Portable representations for newly produced provenance, not filesystem lookup.

Paths under the project are relative to its root. External inputs and output
directories are represented by their command-line roles; content hashes still
identify input files. Original archived records are never rewritten.
"""
from pathlib import Path

from .storage import ROOT

PROJECT_ROOT = ROOT.parents[2]
PATH_OPTIONS = {"--input", "--selection", "--mapping", "--catalog", "--data-dir",
                "--targets-file", "--output", "--output-dir"}


def portable_path(value, role="external", *, directory=False):
    path = Path(value).resolve()
    try:
        relative = path.relative_to(PROJECT_ROOT)
        return relative.as_posix() if relative.parts else "."
    except ValueError:
        return f"<{role}>" if directory else f"<{role}>/{path.name}"


def portable_argv(arguments):
    """Normalize only path arguments; keep the user's question verbatim."""
    values = [str(value) for value in arguments]
    if not values:
        return []
    result = ["python"]
    option = None
    for index, value in enumerate(values[1:], 1):
        if index == 1:
            result.append(portable_path(value, "entrypoint"))
        elif option in PATH_OPTIONS:
            result.append(portable_path(value, option[2:], directory=option.endswith("dir")))
            option = None
        elif value.split("=", 1)[0] in PATH_OPTIONS and "=" in value:
            flag, path = value.split("=", 1)
            result.append(flag + "=" + portable_path(path, flag[2:], directory=flag.endswith("dir")))
        else:
            result.append(value)
            option = value if value.startswith("--") else None
    return result


def path_convention():
    return {"path_base": "project_root", "external_paths": "named_argument_placeholders"}
