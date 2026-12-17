# Changelog

## 1.1.0 - unreleased

- Versions cover the whole file. Before, only the first 5 KB was saved, and restoring a longer file mixed old and new contents.
- Undelete survives a reboot. The list of deleted files used to live in memory only.
- `tests/powercut.py` cuts the power after every disk write and checks the disk.
- Creating or restoring a version can no longer write past its share of the log.
- `version_list` checks the whole user buffer instead of only its first byte.
- Removed the in-memory block counts and the headers for features that were never written (journal, deduplication, snapshot table).
- The disk image is 4 MB instead of 500 KB. Old images don't work with this kernel.

## 1.0.0 - 2026-12-13

- ChronoFS on xv6: per-file versions (`mkver`, `isver`, `restorever`), named snapshots (`mksnap`, `restore_snap`) and undelete (`recover`).
- Builds with current gcc; CI boots the kernel in QEMU and checks restore and recover.
