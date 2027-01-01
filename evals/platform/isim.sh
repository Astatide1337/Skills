#!/usr/bin/env bash
set -eu
src=$(realpath "$(dirname "$0")/Input.m")
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export ISIM_DATA="$tmp/data"
cd "$tmp"
mkdir Input.app
cat >Input.app/Info.plist <<'PLIST'
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>local.skills.Input</string>
<key>CFBundleExecutable</key><string>Input</string>
<key>CFBundleName</key><string>Input</string>
<key>CFBundlePackageType</key><string>APPL</string>
</dict></plist>
PLIST
isim cc -fobjc-arc "$src" -framework UIKit -framework Foundation -o Input.app/Input
timeout 25 isim run Input.app --headless
