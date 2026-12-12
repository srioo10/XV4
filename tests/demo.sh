#!/bin/bash
# Boots XV4 in QEMU, runs the ChronoFS demo from the README and checks the restored contents.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -f fs.img && make -s xv6.img fs.img
out=$( (sleep 5
  for c in 'echo hello world > notes' 'mkver notes good' 'echo OOPS > notes' 'mkver notes broken' \
           'restorever notes 1' 'cat notes' 'echo todo list > todo' 'mkver todo v1' 'rm todo' 'recover todo' 'cat todo'; do
    echo "$c"; sleep 2
  done; sleep 3) | timeout 60 qemu-system-i386 -nographic -drive file=fs.img,index=1,media=disk,format=raw \
      -drive file=xv6.img,index=0,media=disk,format=raw -smp 2 -m 512 2>&1 | tr -d '\r' || true)
echo "$out" | sed -n '/starting sh/,$p'
echo "$out" | grep -q "restored to version 1" && echo "$out" | grep -qx 'hello world' \
  && echo "$out" | grep -q "recovered successfully" && echo "$out" | grep -qx 'todo list' \
  && echo "ok: restore and recover work" || { echo "FAIL"; exit 1; }
