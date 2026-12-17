#!/usr/bin/env python3
"""Programs must not be able to delete the trash folder or put things in it, and normal undelete must keep working."""
import os, shutil, subprocess, sys, tempfile
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); sys.path.insert(0, "tests")
from powercut import Guest

subprocess.run("rm -f fs.img && make -s xv6.img fs.img", shell=True, check=True)
with tempfile.TemporaryDirectory() as d:
    shutil.copy("fs.img", f"{d}/fs.img"); g = Guest(f"{d}/fs.img")
    for attack, says in (("rm .deleted", "failed"), ("mkdir .deleted/sub", "failed"), ("echo x > .deleted/file", "failed"), ("ln README.md .deleted/link", "failed")):
        out = g.run(attack); assert says in out, f"{attack!r} was allowed: {out!r}"
    for c in ("mkdir d", "echo keep me > f", "mkver f one", "rm f", "recover f"): g.run(c)
    assert "keep me" in g.run("cat f"); g.run("rm f"); g.run("rm .deleted/f"); assert "keep me" not in g.run("recover f")
    g.off()
print("ok: the trash can't be deleted or filled by programs, and undelete still works")
