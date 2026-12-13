# XV4: ChronoFS

[![test](https://github.com/srioo10/XV4/actions/workflows/test.yml/badge.svg)](https://github.com/srioo10/XV4/actions/workflows/test.yml)

ChronoFS adds file versions, snapshots and undelete to the file system of xv6, MIT's small Unix teaching kernel (x86 version). Save a version of a file, break the file, and get the old contents back, all inside the kernel.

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
```

## How it works

Each on-disk inode gained a `version_head` field. `mkver` calls the `version_create` system call, which allocates a version node block, copies the file's data blocks into fresh blocks, records size, timestamp and a description, and links the node in front of the previous one. The versions of a file form a chain on disk, newest first. `restorever` copies a chosen version's blocks back into the file. Creating or restoring a version runs as one transaction through xv6's log, like any other xv6 write.

A snapshot (`mksnap`) is one version per named file, tagged with the snapshot name; `restore_snap` finds that tag in each file's chain. `recover` brings back a deleted file from its last version. `gc.c` keeps a reference count per version block so blocks can be freed once no version points at them.

## What I added to xv6

| File | Purpose |
|---|---|
| `fs.c`, `fs.h` (ChronoFS sections) | version nodes, version chains, snapshot table |
| `sysfile.c`, `syscall.c`, `syscall.h`, `usys.S`, `user.h` | six new system calls: `version_create`, `version_list`, `version_restore`, `snapshot_create`, `snapshot_restore`, `recover_file` |
| `gc.c`, `gc.h` | block reference counting for versions |
| `snapshot.h`, `recovery.h`, `journal.h` | interfaces for snapshots, recovery and journaling |
| `mkver.c`, `isver.c`, `restorever.c`, `mksnap.c`, `restore_snap.c`, `recover.c`, `testchrono.c` | user programs |

Everything else is upstream xv6.

## Limits

- Versions are taken when you ask (`mkver`, `mksnap`), not on every write.
- Only the 10 direct blocks are versioned, so files up to 5 KB.
- At most 10 versions per file and 100 snapshots.

## Status

Finished course project, version 1.0.0. CI boots it in QEMU and runs the demo on every push.

The full design write-up is in [`xv4-final.pdf`](xv4-final.pdf).

## Licence and credits

Built on [xv6-public](https://github.com/mit-pdos/xv6-public) by MIT PDOS, and released under the same MIT licence (see [LICENSE](LICENSE)).
