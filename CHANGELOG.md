# Changelog

## 1.0.0 - 2026-12-13

- ChronoFS on xv6: per-file versions (`mkver`, `isver`, `restorever`), named snapshots (`mksnap`, `restore_snap`) and undelete (`recover`).
- Builds with current gcc; CI boots the kernel in QEMU and checks restore and recover.
