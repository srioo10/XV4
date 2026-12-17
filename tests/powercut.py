#!/usr/bin/env python3
"""Cut the power after every single disk write and check the file system each time.

QEMU records each write the guest makes. For every prefix of that record this script rebuilds the disk,
replays xv6's log the way the kernel does at boot, and then checks two things:
  1. the disk is consistent: no block used twice, none leaked, link counts right;
  2. mkver, restorever, rm and recover are all or nothing: the disk is in the state before the command or after it.
A few of the cut disks are also booted, to check that the real kernel recovers to the same bytes.
"""
import atexit, os, select, struct, subprocess, sys, tempfile, time
from collections import Counter

B, NDIRECT, T_DIR, T_FILE = 512, 10, 1, 2
ATOMIC = ("mkver", "restorever", "rm", "recover")
COMMANDS = ["echo small one > notes", "mkver notes good", "echo oops > notes", "restorever notes 0",
            "cat README.md README.md README.md README.md > big", "mkver big first", "grep the README.md > big", "mkver big second",
            "restorever big 1", "rm big", "recover big", "restorever big 0", "rm big", "echo again > big", "mkver big third", "rm big",
            "rm .deleted/big", *[f"mkver notes v{i}" for i in range(11)], "restorever notes 9"]


class Guest:
    def __init__(self, disk, log=None):
        drive = f"driver=raw,node-name=d,file.driver=file,file.filename={disk}"
        if log:
            open(log, "wb").close()
            drive = (f"driver=blklogwrites,node-name=d,log-sector-size=512,file.driver=raw,file.file.driver=file,file.file.filename={disk},"
                     f"log.driver=raw,log.file.driver=file,log.file.filename={log}")
        self.p = subprocess.Popen(["qemu-system-i386", "-nographic", "-m", "512", "-smp", "1", "-drive", "file=xv6.img,index=0,media=disk,format=raw",
                                   "-blockdev", drive, "-device", "ide-hd,drive=d,bus=ide.0,unit=1"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        atexit.register(self.p.kill)
        self.until("$ ")

    def until(self, what, timeout=60):
        out, end = "", time.monotonic() + timeout
        while not out.endswith(what):
            if not select.select([self.p.stdout], [], [], max(0, end - time.monotonic()))[0]: sys.exit(f"guest went quiet. Last output:\n{out[-800:]}")
            data = os.read(self.p.stdout.fileno(), 4096)
            if not data or "panic" in out: sys.exit(f"guest died:\n{out[-800:]}")
            out += data.decode(errors="replace")
        return out

    def run(self, line):
        for c in line + "\n": self.p.stdin.write(c.encode()); self.p.stdin.flush(); time.sleep(0.004)
        return self.until("\n$ ")

    def off(self): self.p.terminate(); self.p.wait()


def writes(log):
    """[(byte offset, data)] from QEMU's dm-log-writes file."""
    raw, at, out = open(log, "rb").read(), 512, []
    while at + 32 <= len(raw):
        sector, count, flags, _ = struct.unpack_from("<4Q", raw, at); at += 512
        if flags & 4 or count == 0: continue
        out.append((sector * 512, raw[at:at + count * 512])); at += count * 512
    return out


class Disk:
    def __init__(self, image):
        self.d = bytearray(image)
        self.size, _, self.ninodes, self.nlog, self.logstart, self.inodestart, self.bmapstart = struct.unpack_from("<7I", self.d, B)
        n, *where = struct.unpack_from("<31I", self.block(self.logstart))           # replay a committed transaction
        for i in range(n): self.d[where[i] * B:where[i] * B + B] = self.block(self.logstart + 1 + i)
        struct.pack_into("<I", self.d, self.logstart * B, 0)

    def block(self, n): return bytes(self.d[n * B:n * B + B])

    def tree(self, addrs, indirect, size):
        """Contents of a block tree; notes each block it uses."""
        self.used.update(a for a in addrs if a); more = []
        if indirect:
            self.used[indirect] += 1; more = struct.unpack("<128I", self.block(indirect)); self.used.update(a for a in more if a)
        want = -(-size // B); got = [*addrs, *more][:want]
        if len(got) < want or 0 in got: raise AssertionError("a file is missing blocks")
        return b"".join(map(self.block, got))[:size]

    def state(self):
        """Check the whole disk. Returns {inode: (type, contents, [older versions])}."""
        self.used, links, nlink, out = Counter(), Counter(), {}, {}
        for i in range(1, self.ninodes):
            f = struct.unpack_from("<4h14I", self.d, (self.inodestart + i // 8) * B + i % 8 * 64); kind, nlink[i], size = f[0], f[3], f[4]
            if kind == 0: continue
            if kind not in (T_DIR, T_FILE): out[i] = (kind, b"", []); continue
            data = self.tree(f[5:15], f[15], size); vblock, old = f[17], []
            while vblock:
                self.used[vblock] += 1; v = struct.unpack_from("<15I32s", self.block(vblock))
                old.append((v[15], self.tree(v[2:12], v[12], v[14]))); vblock = v[1]
            out[i] = (kind, data, old)
            if kind == T_DIR:
                for at in range(0, size, 16):
                    inum, name = struct.unpack_from("<H14s", data, at)
                    if inum and name.rstrip(b"\0") != b".": links[inum] += 1
        assert max(self.used.values()) == 1, f"blocks used twice: {[b for b, n in self.used.items() if n > 1]}"
        first = self.bmapstart + self.size // (B * 8) + 1
        marked = {b for b in range(first, self.size) if self.d[self.bmapstart * B + b // 8] >> b % 8 & 1}
        assert marked == set(self.used), f"lost blocks {sorted(marked - set(self.used))[:5]}, unmarked blocks {sorted(set(self.used) - marked)[:5]}"
        for i in out: assert links[i] == nlink[i] or i == 1, f"inode {i}: {links[i]} names, link count {nlink[i]}"
        for i in links: assert i in out, f"a name points at free inode {i}"
        return out


def main():
    os.chdir(os.path.join(os.path.dirname(__file__), ".."))
    if os.path.exists("fs.img"): os.remove("fs.img")
    subprocess.run(["make", "-s", "xv6.img", "fs.img"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    start = open("fs.img", "rb").read()
    with tempfile.TemporaryDirectory() as tmp:
        disk, log = f"{tmp}/fs.img", f"{tmp}/log"; open(disk, "wb").write(start)
        g = Guest(disk, log); marks = [len(writes(log))]
        for c in COMMANDS:
            out = g.run(c); marks.append(len(writes(log)))
            if "fail" in out or "error" in out: sys.exit(f"FAIL {c}: {out}")
        g.off(); ws = writes(log); image = bytearray(start); cuts = boots = 0
        for at, data in ws[:marks[0]]: image[at:at + len(data)] = data
        before = Disk(image).state()
        for c, a, b in zip(COMMANDS, marks, marks[1:]):
            states, halfway = [before], None
            for at, data in ws[a:b]:
                image[at:at + len(data)] = data; d = Disk(image); cuts += 1
                try: now = d.state()
                except AssertionError as e: sys.exit(f"FAIL power cut after write {cuts} ({c}): {e}")
                if now != states[-1]:
                    states.append(now)
                    halfway = bytes(image), bytes(d.d)                             # committed, but not yet copied into place
            if c.split()[0] in ATOMIC:
                if len(states) > 2: sys.exit(f"FAIL {c} is not atomic: {len(states)} states")
                if halfway and boots < 6:
                    open(disk, "wb").write(halfway[0]); Guest(disk).off(); boots += 1
                    if open(disk, "rb").read() [(2 + 30) * B:] != halfway[1][(2 + 30) * B:]: sys.exit(f"FAIL the kernel recovered {c} differently")
            before = states[-1]
        files = {i: s for i, s in before.items() if s[0] == T_FILE}
        assert max(len(s[2]) for s in files.values()) == 10, "old versions are not dropped"
        assert any(s[1] == b"small one\n" for s in files.values()), "notes was not restored"
        print(f"ok: {len(COMMANDS)} commands, {cuts} power cuts, disk consistent after each; kernel recovery matched on {boots} booted disks")


if __name__ == "__main__": main()
