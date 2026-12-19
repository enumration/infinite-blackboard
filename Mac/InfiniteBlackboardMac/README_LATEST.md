# 高解像度画像・数式対応（2026-11-20）

独立TikZ図、数式内TikZ、インラインTikZ、TeX特有の数式をPDFベクトル原本から幅3072–4096pxを目標としてPNG化し、余白を切り詰めて表示します。本文幅の約85%を100%表示の基準とし、「図の大きさ」で手動調整できます。`cases`がMathMLへ変換できる場合はそのまま保持し、できない場合はTeX画像化を試みます。`\colorbox`などの色付き数式はLaTeXから高解像度画像として生成します。

macOSアプリは署名したCoreGraphics helperで高解像度描画と余白除去を行います（実機でのSwiftコンパイル・Sandbox動作は未検証）。手動変換はpdftocairo推奨です。sipsによる低解像度変換の場合は画質が不足する場合があります。元のTeX原稿は変更しません。

---

# Infinite Blackboard Converter — 2026-11-20 TightCrop Update

## 本更新の内容

- TikZ・TeX固有の数式画像: PDFを高解像度PNG化したあと、透明または白色の不要な余白を除去します。画像化後の図文字・ラベルは保持し、外周に少量の安全余白を残します。変換時の入力 `.tex` は変更しません。
- 独立したTikZ図・画像化された数式・一般のfigure: ブラウザの「図の大きさ」で **20〜600%** に変更可能。独立TikZは初期表示を本文幅の約85%に設定します。inline TikZは本文文字サイズ（最大70 pt）に追従します。
- `cases`、`gather`/`gather*`、`\eqref` の番号付き内部リンク、`\appendix` の見出しと相互参照に対応します。従来の表罫線の処理は変更していません。
- デモは `how_to_use/talk.tex` と `linear_algebra_lecture/talk.tex` の2原稿だけです。個々の検証例は `how_to_use` に統合しました。
- 数式内のローカル `.sty`、`\Im`、`proof`、`\zcref`、参考文献等への既存の対応は継承します。ただし任意の独自マクロを保証するものではありません。

### オフラインと画質
PNG画像の余白を識別する処理はPython標準ライブラリのみで動作します。Pillowなど新たなPythonパッケージの導入は不要です。PDF描画は既存の `pdftocairo` またはmacOSのCoreGraphics helperを用います。PNG以外のSVG出力には、この余白除去を適用しません。

### 検証上の注意
LinuxでPandoc、LuaLaTeX、Popplerとブラウザ上の実表示を検証しました。Mac用SwiftUI `.app` のmacOS実機ビルド・App Sandbox内実行はまだ検証していません。Mac版はソースZIPで、`InfiniteBlackboardMac` 内で `bash make-app.command` を実行する必要があります。既存のHTMLは再変換してください。

---

