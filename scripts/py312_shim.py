"""Non-invasive compatibility launcher for PyCG v1 and JARVIS.

Supports opt-in shims without modifying a single byte of upstream source code:
  --preload-importlib : Pre-imports importlib.abc & importlib.metadata (needed on Python 3.10+/3.12+)
  --fix-os-sep        : Patches utils.to_mod_name to handle Windows os.sep ('\\') in addition to '/'
  --add-pkg-syspath   : Inserts --package directory onto sys.path (works around the commented-out
                        sys.path.insert in JARVIS's bundled tool/pycg/machinery/imports.py:229)
"""

from __future__ import annotations

import os
import runpy
import sys


def main() -> None:
    args = sys.argv[1:]
    preload_importlib = False
    fix_os_sep = False
    add_pkg_syspath = False

    while args and args[0].startswith("--"):
        flag = args.pop(0)
        if flag == "--preload-importlib":
            preload_importlib = True
        elif flag == "--fix-os-sep":
            fix_os_sep = True
        elif flag == "--add-pkg-syspath":
            add_pkg_syspath = True
        else:
            sys.stderr.write(f"Unknown launcher flag: {flag}\n")
            sys.exit(2)

    if len(args) < 2:
        sys.stderr.write("Usage: py312_shim.py [--preload-importlib] [--fix-os-sep] [--add-pkg-syspath] <tool_dir> <entry_script> [tool_args...]\n")
        sys.exit(2)

    tool_dir = os.path.abspath(args[0])
    entry_script = os.path.abspath(args[1])
    tool_args = args[2:]

    if preload_importlib:
        import codecs
        import encodings.utf_8  # noqa: F401
        import importlib.abc  # noqa: F401
        import importlib.metadata  # noqa: F401
        import locale

        # Preload active stdio/filesystem/locale codecs before PyCG/JARVIS hooks
        # sys.path_hooks; otherwise PYTHONIOENCODING=utf-8 on non-UTF-8 Windows
        # locales can fail when open() lazily imports the default ANSI codec.
        for enc in {
            "utf-8",
            locale.getpreferredencoding(False),
            sys.getdefaultencoding(),
            sys.getfilesystemencoding(),
            os.environ.get("PYTHONIOENCODING", "").split(":")[0],
        }:
            if enc:
                try:
                    codecs.lookup(enc)
                except LookupError:
                    pass

    sys.path.insert(0, tool_dir)

    if add_pkg_syspath and "--package" in tool_args:
        idx = tool_args.index("--package")
        if idx + 1 < len(tool_args):
            pkg_dir = os.path.abspath(tool_args[idx + 1])
            sys.path.insert(0, pkg_dir)

    if fix_os_sep:
        import utils
        import utils.common as ucommon

        def _cross_platform_to_mod_name(name: str, package=None) -> str:
            return os.path.splitext(name)[0].replace("\\", ".").replace("/", ".")

        ucommon.to_mod_name = _cross_platform_to_mod_name
        utils.to_mod_name = _cross_platform_to_mod_name

    sys.argv = [entry_script, *tool_args]
    runpy.run_path(entry_script, run_name="__main__")


if __name__ == "__main__":
    main()
