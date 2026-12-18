"""Verify retained setup dependencies against a freshly verified extraction."""

from hashlib import file_digest
from pathlib import Path
import os
import re
import stat
import sys


def walk_error(error):
    raise error


def scan(root):
    entries = {}
    for directory, subdirs, files in os.walk(root, followlinks=False, onerror=walk_error):
        for name in (*subdirs, *files):
            path = Path(directory) / name
            try:
                info = path.lstat()
            except FileNotFoundError:
                # A running interpreter renames its temporary bytecode files.
                if path.parent.name == "__pycache__":
                    continue
                raise
            mode = info.st_mode
            if getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
                if not stat.S_ISLNK(mode):
                    raise ValueError("unexpected Windows reparse point")
            key = path.relative_to(root)
            if stat.S_ISLNK(mode):
                entries[key] = ("link", os.readlink(path))
                if name in subdirs:
                    subdirs.remove(name)
            elif stat.S_ISDIR(mode):
                entries[key] = ("directory",)
            elif stat.S_ISREG(mode):
                try:
                    with path.open("rb") as stream:
                        entries[key] = ("file", file_digest(stream, "sha256").hexdigest())
                except FileNotFoundError:
                    if path.parent.name == "__pycache__":
                        continue
                    raise
            else:
                raise ValueError("unexpected file type")
    return entries


def source_bytecode(path, entry, expected):
    if path.parent.name != "__pycache__" or entry[0] != "file":
        return False
    match = re.fullmatch(r"(.+)\.cpython-[0-9]+(?:\.opt-[0-9]+)?\.pyc", path.name)
    if match is None:
        return False
    source = path.parent.parent / (match[1] + ".py")
    return expected.get(source, (None,))[0] == "file"


def cached_bytecode(path, entry, expected):
    # Python owns every regular file in a __pycache__ directory of verified
    # source, including its temporary files while a collector is running.
    if path.parent.name != "__pycache__" or entry[0] != "file":
        return False
    parent = path.parent.parent
    return expected.get(parent, ("directory",) if str(parent) == "." else None) == ("directory",)


def verify(reference, retained):
    expected, actual = scan(reference), scan(retained)
    for path, entry in expected.items():
        if not source_bytecode(path, entry, expected) and actual.get(path) != entry:
            raise ValueError("retained content differs from its verified archive")

    bytecode, directories = [], []
    for path, entry in actual.items():
        if source_bytecode(path, entry, expected) or (path not in expected and cached_bytecode(path, entry, expected)):
            bytecode.append(path)
        elif path not in expected:
            parent = expected.get(path.parent, ("directory",) if str(path.parent) == "." else None)
            if path.name == "__pycache__" and entry == ("directory",) and parent == ("directory",):
                directories.append(path)
            else:
                raise ValueError("unexpected retained file")
        elif entry != expected[path]:
            # Reject a link or a directory substituted for compiled bytecode.
            raise ValueError("unexpected type for retained bytecode")

    # Python may rewrite bytecode shipped in the archive after relocation.
    # Retain the verified source and remove its regular bytecode before reuse.
    for item in bytecode:
        (retained / item).unlink(missing_ok=True)
    for item in directories:
        try:
            (retained / item).rmdir()
        except OSError:
            # The running interpreter may have written new bytecode; an empty
            # or regenerated cache directory beside verified source is harmless.
            pass


if __name__ == "__main__":
    try:
        verify(Path(sys.argv[1]), Path(sys.argv[2]))
    except (OSError, ValueError):
        sys.exit("Retained setup dependency failed verification. Choose a clean setup data directory.")
