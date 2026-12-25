#!/bin/bash
# Builds build/MagliasinaNG.app (Intel + Apple Silicon, macOS 12 or newer) and build/MagliasinaNG-mac.zip. Needs Xcode or its
# command line tools, and python3. The app is signed ad hoc: no Apple developer account, so macOS asks the first time it is opened.
set -euo pipefail
cd "$(dirname "$0")"

ZLIB=1.3.1
ZLIB_SHA=9a93b2b7dfdac77ceba5a558a580e74667dd6fede4585b91eefb60f03b72df23
if [ ! -f Sources/CZlib/deflate.c ]; then
  tmp=$(mktemp -d)
  curl -fsSL --retry 4 -o "$tmp/zlib.tar.gz" "https://github.com/madler/zlib/releases/download/v$ZLIB/zlib-$ZLIB.tar.gz"
  echo "$ZLIB_SHA  $tmp/zlib.tar.gz" | shasum -a 256 -c -
  tar -xzf "$tmp/zlib.tar.gz" -C "$tmp"
  mkdir -p Sources/CZlib/include
  for f in adler32.c crc32.c crc32.h deflate.c deflate.h inffast.c inffast.h inffixed.h inflate.c inflate.h inftrees.c inftrees.h \
           trees.c trees.h zutil.c zutil.h gzguts.h LICENSE; do cp "$tmp/zlib-$ZLIB/$f" Sources/CZlib/; done
  cp "$tmp/zlib-$ZLIB/zlib.h" "$tmp/zlib-$ZLIB/zconf.h" Sources/CZlib/include/
fi

VERSION=$(tr -d '[:space:]' < VERSION)
# one architecture after the other: `swift build --arch x --arch y` needs the whole of Xcode
for arch in arm64 x86_64; do swift build -c release --triple "$arch-apple-macosx12.0" --scratch-path ".build/$arch"; done

rm -rf ./build
APP=build/MagliasinaNG.app
R="$APP/Contents/Resources"
mkdir -p "$APP/Contents/MacOS" "$R" build/icon.iconset
lipo -create -output "$APP/Contents/MacOS/MagliasinaNG" .build/arm64/release/MagliasinaNG .build/x86_64/release/MagliasinaNG
python3 make_texts.py "$R/Texts"
cp ../../launcher/Assets/hero.jpg ../../launcher/Assets/logo_sign.png ../../launcher/Assets/Archivo-Bold.ttf "$R/"
cp Sources/CZlib/LICENSE "$R/zlib_LICENSE.txt"
for s in 16 32 128 256 512; do
  sips -z $s $s Assets/icon_1024.png --out build/icon.iconset/icon_${s}x${s}.png > /dev/null
  sips -z $((s * 2)) $((s * 2)) Assets/icon_1024.png --out build/icon.iconset/icon_${s}x${s}@2x.png > /dev/null
done
iconutil -c icns -o "$R/icon.icns" build/icon.iconset
BOARDS=$(python3 -c 'import json; print(json.load(open("../../classifiche/deployed.json"))["url"])')
cat > "$APP/Contents/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleIdentifier</key><string>ch.wintrymichi.magliasinang.launcher</string>
  <key>CFBundleName</key><string>MagliasinaNG</string>
  <key>CFBundleDisplayName</key><string>MagliasinaNG</string>
  <key>CFBundleExecutable</key><string>MagliasinaNG</string>
  <key>CFBundleIconFile</key><string>icon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>CFBundleVersion</key><string>$VERSION</string>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
  <key>LSApplicationCategoryType</key><string>public.app-category.utilities</string>
  <key>LSMultipleInstancesProhibited</key><true/>
  <key>NSHighResolutionCapable</key><true/>
  <key>MagliasinaBoards</key><string>$BOARDS</string>
</dict></plist>
P
plutil -lint "$APP/Contents/Info.plist"
codesign --force --sign - "$APP"
codesign --verify --deep --strict "$APP"
lipo -archs "$APP/Contents/MacOS/MagliasinaNG"
ditto -ck --keepParent "$APP" build/MagliasinaNG-mac.zip
echo "$VERSION" > build/launcher_mac_version.txt
ls -l build
