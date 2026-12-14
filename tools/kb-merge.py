#!/usr/bin/env python3
"""Former name of note-merge.py. Older commands keep working.

  python3 tools/kb-merge.py ~/notes/ceph-lab --topic ceph

Run python3 tools/note-merge.py --help for the options.
"""

from pathlib import Path
import runpy
import sys

sys.dont_write_bytecode = True
TARGET = str(Path(__file__).resolve().with_name("note-merge.py"))
if __name__ == "__main__":
    runpy.run_path(TARGET, run_name="__main__")
else:
    # Imported as a module: expose the same names as note-merge.py.
    globals().update({k: v for k, v in runpy.run_path(TARGET, run_name="note_merge").items()
                      if not k.startswith("__")})
