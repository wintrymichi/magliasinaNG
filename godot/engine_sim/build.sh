#!/bin/sh
# build.sh <godot-cpp> linux|windows...
set -e
here=$(cd "$(dirname "$0")" && pwd); gc=$(cd "$1" && pwd); shift
for os in "$@"; do
    b=${TMPDIR:-/tmp}/engine_sim_$os; more=
    [ $os = windows ] && more="-DCMAKE_SYSTEM_NAME=Windows -DCMAKE_CXX_COMPILER=x86_64-w64-mingw32-g++-posix -DCMAKE_RC_COMPILER=x86_64-w64-mingw32-windres"
    cmake -S "$here" -B "$b" -DCMAKE_BUILD_TYPE=Release -DGODOT_CPP="$gc" -DOUT="$here/../game/bin" $more >"$b.log" 2>&1
    cmake --build "$b" -j"${JOBS:-3}" --target engine_sim >>"$b.log" 2>&1 || { tail -30 "$b.log"; exit 1; }
done
ls -l "$here/../game/bin"
