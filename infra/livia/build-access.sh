#!/bin/bash
set -euo pipefail
umask 077
private_dir=${1:?absolute private directory}
app=${2:?new app bundle}
[[ "$private_dir" = /* && -d "$private_dir" && "$app" = /*.app && ! -e "$app" ]]
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
clang -fobjc-arc -Wall -Wextra -framework Cocoa "$(dirname "$0")/access.m" -o "$app/Contents/MacOS/LiviaAccess"
info="$app/Contents/Info.plist"
plutil -create xml1 "$info"
plutil -insert CFBundleIdentifier -string 'com.rjstudio.livia.access' "$info"
plutil -insert CFBundleExecutable -string LiviaAccess "$info"
plutil -insert CFBundleName -string 'Livia RJ Studio' "$info"
plutil -insert CFBundlePackageType -string APPL "$info"
plutil -insert CFBundleVersion -string 2 "$info"
plutil -insert LiviaPrivateDirectory -string "$private_dir" "$info"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
"$app/Contents/MacOS/LiviaAccess" --check
