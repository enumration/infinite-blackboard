#!/bin/bash
# macOSのみで使用。管理者権限やネットワークを要求しない、ローカルビルド。
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/dist/InfiniteBlackboard.app"
if [ "$(uname -s)" != "Darwin" ]; then
  echo 'このビルドはmacOSで実行してください（Xcode Command Line Toolsが必要）。' >&2
  exit 2
fi
if ! xcrun --find swiftc >/dev/null 2>&1; then
  echo 'swiftcが見つかりません。XcodeまたはXcode Command Line Toolsをインストールしてください。' >&2
  exit 2
fi
if ! command -v codesign >/dev/null 2>&1; then
  echo 'codesignが見つかりません。' >&2
  exit 2
fi
# Pandocはビルド時にMacに既にインストールされたものを取り込む。
# アプリ実行中にHomebrewや外部のPATHを探さずに済むようにする。
PANDOC_SOURCE="$(command -v pandoc || true)"
if [ -z "$PANDOC_SOURCE" ] && [ -x /usr/local/bin/pandoc ]; then
  PANDOC_SOURCE=/usr/local/bin/pandoc
fi
if [ -z "$PANDOC_SOURCE" ] || [ ! -x "$PANDOC_SOURCE" ]; then
  echo 'Pandocが見つかりません。ターミナルで command -v pandoc を確認してください。' >&2
  exit 2
fi
printf 'Pandocの取り込み元: %s\n' "$PANDOC_SOURCE"
mkdir -p "$HERE/dist"
rm -rf "$OUT"
mkdir -p "$OUT/Contents/MacOS" "$OUT/Contents/Resources"
cp "$HERE/App/Info.plist" "$OUT/Contents/Info.plist"
# Use the supplied self-contained app icon. No network or build-time image tools.
for icon in BlackboardIcon.icns BlackboardIcon.png; do
  if [ ! -f "$HERE/App/$icon" ]; then
    echo "App icon is missing: $HERE/App/$icon" >&2
    exit 2
  fi
  cp "$HERE/App/$icon" "$OUT/Contents/Resources/$icon"
done
# Confirm complete vendored Python packages before building: previous archive
# accidentally omitted __init__.py and reported a misleading pip error.
for required in bs4/__init__.py bs4/builder/__init__.py soupsieve/__init__.py typing_extensions.py; do
  if [ ! -f "$HERE/Resources/converter/vendor/$required" ]; then
    echo "内蔵Pythonライブラリに不足: $required" >&2
    exit 2
  fi
done
cp -R "$HERE/Resources/converter" "$OUT/Contents/Resources/converter"
# swiftcはホストMac用にビルド。機械ごとのSwift runtimeはmacOSに含まれる。
xcrun swiftc -swift-version 5 -parse-as-library -O \
  -framework SwiftUI -framework AppKit \
  "$HERE/App/InfiniteBlackboardApp.swift" \
  -o "$OUT/Contents/MacOS/InfiniteBlackboard"
# Pandocはapp内のhelper実行ファイルとして配置し、sandbox継承権限を付けて署名。
# 権限の追加はしない。Pandocは個人のMacからビルド時にコピーされ、ZIPには同梱しない。
cp -L "$PANDOC_SOURCE" "$OUT/Contents/MacOS/pandoc"
chmod 755 "$OUT/Contents/MacOS/pandoc"
codesign --force --sign - --identifier 'org.infiniteblackboard.converter.pandoc' \
  --entitlements "$HERE/App/HelperEntitlements.plist" \
  "$OUT/Contents/MacOS/pandoc"
# TikZ helper: copying lualatex alone is insufficient.  Once the executable
# is moved inside the app, Kpathsea's implicit relative TEXMFCNF search stops
# pointing to the installed TeX Live tree.  The sandbox may also prohibit
# reading files from /usr/local/texlive unless the user explicitly grants it.
# Copy the installed TeX configuration and pre-built format into read-only app
# Resources.  The full installed TeX Live tree remains on the Mac; see README.
LATEX_SOURCE="$(command -v lualatex || true)"
if [ -z "$LATEX_SOURCE" ] && [ -x /Library/TeX/texbin/lualatex ]; then
  LATEX_SOURCE=/Library/TeX/texbin/lualatex
fi
KPSE_SOURCE="$(command -v kpsewhich || true)"
if [ -z "$KPSE_SOURCE" ] && [ -x /Library/TeX/texbin/kpsewhich ]; then
  KPSE_SOURCE=/Library/TeX/texbin/kpsewhich
fi
if [ -n "$LATEX_SOURCE" ] && [ -x "$LATEX_SOURCE" ] &&
   [ -n "$KPSE_SOURCE" ] && [ -x "$KPSE_SOURCE" ]; then
  TEXROOT="$("$KPSE_SOURCE" -var-value=TEXMFROOT 2>/dev/null || true)"
  FORMAT_SOURCE="$("$KPSE_SOURCE" -format=fmt lualatex.fmt 2>/dev/null || true)"
  if [ -z "$FORMAT_SOURCE" ]; then
    FORMAT_SOURCE="$("$KPSE_SOURCE" -engine=luahbtex -format=fmt lualatex.fmt 2>/dev/null || true)"
  fi
  if [ -z "$FORMAT_SOURCE" ]; then
    FORMAT_SOURCE="$("$KPSE_SOURCE" lualatex.fmt 2>/dev/null || true)"
  fi
  if [ -z "$FORMAT_SOURCE" ] && [ -n "$TEXROOT" ] && [ -d "$TEXROOT/texmf-var/web2c" ]; then
    FORMAT_SOURCE="$(find "$TEXROOT/texmf-var/web2c" -name 'lualatex.fmt' -type f -print -quit 2>/dev/null || true)"
  fi
  CNF_SOURCE_LIST="$("$KPSE_SOURCE" -all texmf.cnf 2>/dev/null || true)"
  if [ -n "$TEXROOT" ] && [ -d "$TEXROOT/texmf-dist" ] &&
     [ -n "$FORMAT_SOURCE" ] && [ -r "$FORMAT_SOURCE" ] &&
     [ -n "$CNF_SOURCE_LIST" ]; then
    # Preserve kpsewhich's configuration precedence: each file needs a
    # separate directory because every file is named texmf.cnf.
    CNF_RESOURCE="$OUT/Contents/Resources/texlive-cnf"
    FORMAT_RESOURCE="$OUT/Contents/Resources/texlive-formats"
    mkdir -p "$CNF_RESOURCE" "$FORMAT_RESOURCE"
    CNF_INDEX=0
    CNF_DIRS=""
    while IFS= read -r CONFIG_FILE; do
      [ -n "$CONFIG_FILE" ] || continue
      [ -r "$CONFIG_FILE" ] || continue
      # Avoid accidentally bundling a user's private texmf.cnf.
      # The distribution configuration, not personal overrides, is sufficient
      # for the isolated TikZ renderer.
      case "$CONFIG_FILE" in
        "$TEXROOT"/*) ;;
        *) continue ;;
      esac
      TARGET_DIR="$CNF_RESOURCE/$CNF_INDEX"
      mkdir -p "$TARGET_DIR"
      cp -L "$CONFIG_FILE" "$TARGET_DIR/texmf.cnf"
      if [ -n "$CNF_DIRS" ]; then CNF_DIRS="$CNF_DIRS:"; fi
      CNF_DIRS="$CNF_DIRS$TARGET_DIR"
      CNF_INDEX=$((CNF_INDEX + 1))
    done <<EOF_CNF
$CNF_SOURCE_LIST
EOF_CNF
    if [ "$CNF_INDEX" -eq 0 ]; then
      echo '警告: texmf.cnfを読み取れません。TikZ用helperは含めません。' >&2
    else
      cp -L "$FORMAT_SOURCE" "$FORMAT_RESOURCE/lualatex.fmt"
      cp -L "$LATEX_SOURCE" "$OUT/Contents/MacOS/lualatex"
      chmod 755 "$OUT/Contents/MacOS/lualatex"
      codesign --force --sign - --identifier 'org.infiniteblackboard.converter.lualatex' \
        --entitlements "$HERE/App/HelperEntitlements.plist" \
        "$OUT/Contents/MacOS/lualatex"
      printf '%s\n' "$TEXROOT" > "$OUT/Contents/Resources/texlive-root.txt"
      # Resolve system tree variables on the host; they may otherwise expand
      # relative to the new binary location inside Contents/MacOS.
      for variable in TEXMFDIST TEXMFSYSVAR TEXMFSYSCONFIG TEXMFLOCAL; do
        variable_value="$("$KPSE_SOURCE" -var-value="$variable" 2>/dev/null || true)"
        if [ -n "$variable_value" ]; then
          printf '%s=%s\n' "$variable" "$variable_value" >> "$OUT/Contents/Resources/texlive-paths.env"
        fi
      done
      printf 'TeX Live helperの取り込み元: %s\n' "$LATEX_SOURCE"
      printf 'TeX Live root: %s\n' "$TEXROOT"
      printf 'TeX設定: %s 件のtexmf.cnfをアプリ内へ取り込み\n' "$CNF_INDEX"
      printf 'TeXフォーマット: %s をアプリ内へ取り込み\n' "$FORMAT_SOURCE"
    fi
  else
    echo '注意: texmf.cnfまたはlualatex.fmtを確認できないため、TikZ helperは取り込みません。' >&2
    echo '確認: kpsewhich -all texmf.cnf; kpsewhich -format=fmt lualatex.fmt' >&2
  fi
else
  echo '注意: LuaLaTeXまたはkpsewhichが見つかりません。TikZなしの原稿は変換できます。'
fi
# If Poppler exists, package the PDF renderer too; otherwise on macOS the
# converter falls back to /usr/bin/sips without downloading anything.
PDFTOCAIRO_SOURCE="$(command -v pdftocairo || true)"
if [ -n "$PDFTOCAIRO_SOURCE" ] && [ -x "$PDFTOCAIRO_SOURCE" ]; then
  cp -L "$PDFTOCAIRO_SOURCE" "$OUT/Contents/MacOS/pdftocairo"
  chmod 755 "$OUT/Contents/MacOS/pdftocairo"
  codesign --force --sign - --identifier 'org.infiniteblackboard.converter.pdftocairo' \
    --entitlements "$HERE/App/HelperEntitlements.plist" \
    "$OUT/Contents/MacOS/pdftocairo"
  printf 'PDF→PNG helperの取り込み元: %s\n' "$PDFTOCAIRO_SOURCE"
else
  echo 'pdftocairoは見つかりません。PNG変換では後続で同梱する高解像度CoreGraphics helperを優先します。sipsは最終fallbackです。'
fi
# TeX Live dvisvgm preserves PDF glyph outlines as scalable SVG paths.
# This is optional: if unavailable or unable to convert, the Python converter
# falls back to the signed CoreGraphics high-resolution PNG helper.
DVISVGM_SOURCE="$(command -v dvisvgm || true)"
if [ -z "$DVISVGM_SOURCE" ] && [ -x /Library/TeX/texbin/dvisvgm ]; then
  DVISVGM_SOURCE=/Library/TeX/texbin/dvisvgm
fi
if [ -n "$DVISVGM_SOURCE" ] && [ -x "$DVISVGM_SOURCE" ]; then
  cp -L "$DVISVGM_SOURCE" "$OUT/Contents/MacOS/dvisvgm"
  chmod 755 "$OUT/Contents/MacOS/dvisvgm"
  codesign --force --sign - --identifier 'org.infiniteblackboard.converter.dvisvgm' \
    --entitlements "$HERE/App/HelperEntitlements.plist" \
    "$OUT/Contents/MacOS/dvisvgm"
  printf 'PDF→SVG helper: %s（dvisvgm、フォントをパス化）\n' "$DVISVGM_SOURCE"
else
  echo 'dvisvgmは見つかりません。SVG不可時は高解像度PNGに切り替えます。'
fi
# Offline high-DPI PDF renderer. CoreGraphics is a macOS system framework,
# so this helper needs neither Homebrew nor network access at runtime.
# Helper inherits the same App Sandbox permissions as Pandoc/LuaLaTeX.
xcrun swiftc -swift-version 5 -O -framework CoreGraphics -framework ImageIO \
  "$HERE/App/PDFToPNG.swift" -o "$OUT/Contents/MacOS/blackboard-pdf-render"
chmod 755 "$OUT/Contents/MacOS/blackboard-pdf-render"
codesign --force --sign - --identifier 'org.infiniteblackboard.converter.pdf-render' \
  --entitlements "$HERE/App/HelperEntitlements.plist" \
  "$OUT/Contents/MacOS/blackboard-pdf-render"
printf '高解像度PDF描画helper: CoreGraphics (Mac内蔵)\n'
# 外側のアプリは最後に署名する。
codesign --force --sign - --entitlements "$HERE/App/Entitlements.plist" "$OUT"
# Pandocを取り込んだこととその権限を確認する。
codesign --verify --strict "$OUT/Contents/MacOS/pandoc"
for helper in lualatex pdftocairo dvisvgm blackboard-pdf-render; do
  if [ -f "$OUT/Contents/MacOS/$helper" ]; then
    codesign --verify --strict "$OUT/Contents/MacOS/$helper"
  fi
done
codesign --verify --strict "$OUT"
echo
printf '完成: %s\n' "$OUT"
echo 'Finderから.appを開けます。macOSのセキュリティダイアログに従ってください。'
echo 'アプリ本体の権限: codesign -d --entitlements :- "'"$OUT"'"'
echo 'Pandoc helperの権限: codesign -d --entitlements :- "'"$OUT/Contents/MacOS/pandoc"'"' 
