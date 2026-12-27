#!/usr/bin/env bash
set -u
check_py() {
  local bin="$1" out
  out=$("$bin" -c "import sys; print('PYOK' if sys.version_info >= (3, 9) else 'PYOLD')" 2>/dev/null | tr -d '\r') || return 1
  [ "$out" = "PYOK" ]
}
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && check_py "$c"; then
    printf '%s\n' "$c"
    exit 0
  fi
done
if command -v py >/dev/null 2>&1; then
  out=$(py -3 -c "import sys; print('PYOK' if sys.version_info >= (3, 9) else 'PYOLD')" 2>/dev/null | tr -d '\r') || out=""
  if [ "$out" = "PYOK" ]; then
    exe=$(py -3 -c "import sys; print(sys.executable)" 2>/dev/null | tr -d '\r')
    if [ -n "$exe" ]; then
      printf '%s\n' "$exe"
      exit 0
    fi
  fi
fi
if [ -n "${LOCALAPPDATA:-}" ]; then
  _base="$LOCALAPPDATA"
  command -v cygpath >/dev/null 2>&1 && _base="$(cygpath -u "$LOCALAPPDATA")"
  for exe in "$_base"/Programs/Python/Python3*/python.exe; do
    if [ -x "$exe" ] && check_py "$exe"; then
      printf '%s\n' "$exe"
      exit 0
    fi
  done
fi
echo "ERROR: Python 3.9 이상을 찾지 못했습니다. 윈도우는 winget install --id Python.Python.3.12 -e (winget 없으면 https://www.python.org/downloads/windows/) 설치 후 Claude 앱을 완전히 닫았다가 다시 여세요." >&2
exit 1
