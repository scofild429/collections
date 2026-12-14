"""Shared staging and checked, reversible writes for order and note-merge."""

from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile


@contextmanager
def stage(vault, changes):
    """Build the prospective vault without modifying the source or its inbox."""
    with tempfile.TemporaryDirectory(prefix="kb-preview-") as directory:
        root = Path(directory) / "content"
        for f in vault.folders:
            (root / f).mkdir(parents=True, exist_ok=True)
        for rel in vault.files:
            if rel not in changes:
                shutil.copyfile(vault.root / rel, root / rel)
        for rel, data in changes.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        yield root


def apply(root, before, changes):
    # Create data first and update indexes from leaf to root. Keep the
    # originals for rollback and never replace a concurrent edit.
    written, created = [], []
    try:
        for rel in sorted(changes, key=lambda r: (Path(r).name == "index.md", -r.count("/"), r)):
            path = root / rel
            if path.resolve() != path or path.is_symlink():
                raise ValueError(f"Destination changed: {path}")
            for parent in reversed(path.parents):
                if parent.is_relative_to(root) and not parent.exists():
                    parent.mkdir()
                    created.append(parent)
            write_checked(path, before[rel], changes[rel])
            written.append(rel)
    except BaseException:
        for rel in reversed(written):
            path = root / rel
            try:
                write_checked(path, changes[rel], before[rel])
            except (OSError, ValueError) as error:
                print(f"Review {path}: rollback failed ({error})", file=sys.stderr)
        for folder in reversed(created):
            try:
                folder.rmdir()
            except OSError:
                pass
        raise


def write_checked(path, expected, data):
    if path.is_symlink() or (path.read_bytes() if path.exists() else None) != expected:
        raise ValueError(f"File changed while planning: {path}")
    if data is None:  # rollback of a newly created file
        path.unlink()
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(data)
            handle.close()
            if expected is None:
                os.link(temp, path)  # fails if a file appeared in the meantime
            else:
                temp.chmod(stat.S_IMODE(path.stat().st_mode))
                os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)
