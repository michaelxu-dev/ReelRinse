#!/bin/zsh
# The helper can also be opened through a Finder shortcut.
set -eu
cd "${0:A:h:h}"
if [[ -t 0 && $# == 0 ]]; then
  args=()
  while true; do
    printf '\033[H\033[2J'
    .venv/bin/python -m backend.usage "${args[@]}"
    read -r "choice?回车刷新，d 查看明细，s 查看汇总，q 退出  " || break
    case "$choice" in
      [dD]) args=(--detail) ;;
      [sS]) args=() ;;
      [qQ]) break ;;
    esac
  done
else
  exec .venv/bin/python -m backend.usage "$@"
fi
