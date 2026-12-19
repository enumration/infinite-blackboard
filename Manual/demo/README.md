# Infinite Blackboard — 統合デモ

この配布版には独立した原稿が **2つだけ** 含まれます。細分化された検証例は `how_to_use/talk.tex` に統合しました。

- `how_to_use/talk.tex` : 操作方法・pin・TikZ・MathML・gather/cases・相互参照・付録・各種互換性の説明
- `linear_algebra_lecture/talk.tex` : 元の学部1年生向け線型代数講義
- `tools/` : Mac版と同じPython変換器、CSS、JavaScript、オフラインMathJax

個別研究原稿、追加の`.sty`、`.bib`、その変換HTMLは同梱していません。Mac版とManual版にも個別研究原稿は含まれません。

```bash
python3 tools/convert.py how_to_use/talk.tex -o how_to_use/talk.html
python3 tools/convert.py linear_algebra_lecture/talk.tex -o linear_algebra_lecture/talk.html
```

画像を含むLaTeX原稿を変換する際には、原稿と素材が同一プロジェクトフォルダにある必要があります。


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

