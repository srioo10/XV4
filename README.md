# XV4: ChronoFS

[![test](https://github.com/srioo10/XV4/actions/workflows/test.yml/badge.svg)](https://github.com/srioo10/XV4/actions/workflows/test.yml)

ChronoFS adds file versions, snapshots and undelete to the file system of xv6, MIT's small Unix teaching kernel (x86 version). Save a version of a file, break the file, and get the old contents back, all inside the kernel. Pull the plug halfway and you get the old contents or the new ones, never a mix; a test cuts the power after every single disk write to prove it.

## Demo

A real session in QEMU (`tests/demo.sh` runs this on every push):

```
$ echo hello world > notes
$ mkver notes good
Version created successfully
$ echo OOPS > notes
$ mkver notes broken
Version created successfully
$ isver notes
Versions for notes:
Ver  Time      Size    Blocks  Description
---  ----      ----    ------  -----------
0    960      12       1       broken
1    509      12       1       good
$ restorever notes 1
File 'notes' restored to version 1
$ cat notes
hello world
```

Snapshots and undelete:

```
$ mksnap monday essay todo
Snapshot 'monday' created successfully
$ echo deleted by accident > essay
$ rm todo
$ recover todo
File 'todo' recovered successfully from last version
$ restore_snap monday essay
Restored essay to snapshot 'monday'
$ cat essay
draft one
```

## Build and run

Needs a 32-bit capable gcc and QEMU (Ubuntu: `sudo apt install gcc-multilib qemu-system-x86`, Fedora: `sudo dnf install gcc glibc-devel.i686 qemu-system-x86`). Tested on Ubuntu 24.04 (CI) and Fedora 44. At the `$` prompt, try `ls`, then the commands from the demo.

```bash
git clone https://github.com/srioo10/XV4 && cd XV4
make qemu-nox      # boots xv6 in the terminal; Ctrl-a x to quit
tests/demo.sh      # boots, runs the demo above, checks the restored contents
tests/powercut.py  # cuts the power after every disk write and checks the disk
tests/trash.py     # tries to delete or fill the trash from a program
```

## How it works

Each on-disk inode gained a `version_head` field. `mkver` calls the `version_create` system call, which copies the file's blocks into fresh ones and links a small version node in front of the previous one, so the versions of a file form a chain on disk, newest first. Every version owns its own blocks. The eleventh version pushes out the oldest.

xv6's log holds 30 blocks, and a full-size file has 138. So the copies skip the log: they go straight to blocks that are free on disk, and only the version node, the inode and the free map are logged. If the power goes before the commit, those blocks are still free and nothing happened. This is safe only if no other system call has just freed one of those blocks in a transaction that isn't committed yet, so `mkver` and `restorever` wait for the log to empty and then run alone (`begin_op_alone` in `log.c`). `restorever` copies the old version first and frees the current blocks after, for the same reason.

`rm` on a file that has versions moves it to `/.deleted`, and `recover` moves it back with its whole history, also after a reboot. `rm .deleted/name` deletes it for good. Programs can't delete the trash or put things in it; they used to be able to, and that could crash the kernel. A snapshot (`mksnap`) is one version per named file, tagged with the snapshot name; `restore_snap` finds that tag in each file's chain.

## The power-cut test

`tests/powercut.py` boots the kernel under QEMU, which records every disk write, and runs 29 commands. Then it rebuilds the disk as it was after write 1, write 2, and so on, replays the log as a boot would, and checks that no block is lost or used twice, that link counts are right, and that each `mkver`, `restorever`, `rm` and `recover` either happened completely or not at all. That's about a thousand power cuts in 15 seconds. Six of the cut disks are also booted to confirm that the real kernel recovers to the same bytes.

To check the test itself, I planted three bugs: freeing blocks before copying, writing to the disk before the log commits, and leaking the blocks of dropped versions. It caught all three.

## What I added to xv6

| File | Purpose |
|---|---|
| `fs.c`, `fs.h` (ChronoFS sections) | version nodes, version chains, copying and freeing whole files |
| `log.c` (`begin_op_alone`) | a transaction that runs with the log to itself |
| `sysfile.c`, `syscall.c`, `syscall.h`, `usys.S`, `user.h` | four new system calls (`version_create`, `version_list`, `version_restore`, `recover_file`) and the trash in `unlink` |
| `mkver.c`, `isver.c`, `restorever.c`, `mksnap.c`, `restore_snap.c`, `recover.c` | user programs |
| `tests/` | the demo check and the power-cut test |

Everything else is upstream xv6.

## Limits

- Versions are taken when you ask (`mkver`, `mksnap`), not on every write.
- Each version is a full copy; unchanged blocks are not shared.
- At most 10 versions per file. Files can be up to 69 KB, which is xv6's own limit.
- The trash keeps only the newest deleted file of each name, and space comes back only when you empty it.

## Status

Course project, finished, then reworked. CI boots it in QEMU and runs the demo and the power-cut test on every push.

The design write-up is in [`xv4-final.pdf`](xv4-final.pdf). It describes the first version, which saved only the first 5 KB of a file and forgot deleted files at reboot.

## Licence and credits

Built on [xv6-public](https://github.com/mit-pdos/xv6-public) by MIT PDOS, and released under the same MIT licence (see [LICENSE](LICENSE)).
