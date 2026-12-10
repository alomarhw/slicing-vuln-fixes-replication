#!/usr/bin/env bash
# Build the pinned srcSlice (and prepare the pinned srcML source tree) next to this repository.
# Usage: tools/build_tools.sh [workdir]   (default: ./_tools_build). Needs git, cmake, make, a C++ compiler, libxml2.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
W="${1:-$PWD/_tools_build}"; mkdir -p "$W"; cd "$W"

if [ ! -d srcSlice ]; then
  git clone https://github.com/srcML/srcSlice.git
  git -C srcSlice checkout -q ce86ef8be96f8be1cb32c031842bf5ba7e125105
  git -C srcSlice submodule update --init
  git -C srcSlice apply "$HERE/srcSlice-f25dc5f.patch"
fi
mkdir -p srcSlice-build && cd srcSlice-build
cmake ../srcSlice -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5   # needed with CMake >= 4
make -j"$(getconf _NPROCESSORS_ONLN)"
[ -e bin/srcslice ] || ln -s srcSlice bin/srcslice   # the scripts call 'srcslice'; skip on case-insensitive disks
cd ..
echo "srcSlice: add $W/srcSlice-build/bin to PATH"

if [ ! -d srcML ]; then
  mkdir srcML && git -C srcML init -q
  git -C srcML remote add origin https://github.com/srcML/srcML.git
  git -C srcML fetch -q --depth 1 origin b711de323d98b0cb8fbba0df3b2b55b99e07aed5
  git -C srcML checkout -q FETCH_HEAD
  git -C srcML apply "$HERE/srcML-d6ea83d53.patch"
fi
echo "srcML: patched source in $W/srcML; build it with that repository's BUILD.md"
