#!/bin/bash
cd "$(dirname "$0")" || exit 1
[ -x runtime/python/bin/python3 ] || { echo "Run \"Install Finder (macOS).command\" first."; read -r -p "Press Return to close." _; exit 1; }
exec ./finder --interactive
