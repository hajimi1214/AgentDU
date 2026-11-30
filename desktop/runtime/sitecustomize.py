"""Keep AppContainer temporary directories writable by embedded Python."""

from __future__ import annotations

import os
import sys


def _path_is_inside_temporary_root(path: object, temporary_root: str) -> bool:
    try:
        candidate = os.path.normcase(os.path.realpath(os.path.abspath(os.fsdecode(path))))
        return candidate != temporary_root and os.path.commonpath((temporary_root, candidate)) == temporary_root
    except (OSError, TypeError, ValueError):
        return False


def _enable_appcontainer_temporary_directory_compatibility() -> None:
    temporary_root_value = os.environ.get("AGENTDU_APP_CONTAINER_TEMP_ROOT")
    if not temporary_root_value:
        return

    temporary_root = os.path.normcase(os.path.realpath(os.path.abspath(temporary_root_value)))
    os.environ["TEMP"] = temporary_root
    os.environ["TMP"] = temporary_root
    os.environ["TMPDIR"] = temporary_root
    original_mkdir = os.mkdir

    def appcontainer_mkdir(path: object, mode: int = 0o777, *, dir_fd: int | None = None) -> None:
        if mode == 0o700 and dir_fd is None and _path_is_inside_temporary_root(path, temporary_root):
            mode = 0o777
        original_mkdir(path, mode, dir_fd=dir_fd)

    os.mkdir = appcontainer_mkdir


def _enable_project_import_root() -> None:
    project_root_value = os.environ.get("AGENTDU_PROJECT_IMPORT_ROOT")
    if not project_root_value:
        return

    try:
        project_root = os.path.normcase(os.path.realpath(os.path.abspath(project_root_value)))
        if not os.path.isdir(project_root):
            return
        configured_paths = {
            os.path.normcase(os.path.realpath(os.path.abspath(path or os.getcwd())))
            for path in sys.path
        }
        if project_root not in configured_paths:
            sys.path.insert(0, project_root)
    except (OSError, TypeError, ValueError):
        return


_enable_appcontainer_temporary_directory_compatibility()
_enable_project_import_root()
