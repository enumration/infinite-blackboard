# Infinite Blackboard — PDF content-first rendering (2026-11-21)

## 修正の中心

- Mac CoreGraphics helper (`PDFToPNG.swift`) を二段階描画に変更。低解像度の探索パスでPDF上の実描画領域を求め、**元PDFのベクトル内容**をその領域だけ高画素密度で描き直します。探索用ビットマップを拡大するわけではありません。
- 旧版はPDFページ全体を数千pxにしてからcropしていたため、最終的な図本体が100〜400pxになる場合がありました。修正版のtarget widthは**ページ幅ではなく描画内容の幅**です。
- Poppler版にも同様の描画領域検出とcrop指定を追加。画像全体の再走査は回避し、高解像度PNGで処理時間が極端に増える問題を修正しました。
- `dvisvgm --pdf` が失敗した場合、LuaLaTeX `--output-format=dvi` + `dvisvgm` の経路も試し、無理ならPNGへfallbackします。SVG化をすべてのTeX原稿で保証するものではありません。
- TeX画像化した数式の初期表示幅を上げ、表示倍率も継続して調節できます。
- PNGのピクセル寸法・SVG/PNGの最終形式別件数を変換ログに表示します。キャッシュキーを変更しました。

## 実原稿による検証

検証用原稿「マトロイドと数え上げ.tex」からPNGで14画像を生成し、14件とも4096px幅でした。3×6行列と図1を抜き出して、文字・線・日本語ラベルを確認しました。**検証原稿と付属.sty/.bib/出力HTMLは配布物に収録していません。**

## 注意事項

MacソースのSwift構文検査は行いましたが、この環境はmacOSではないため、CoreGraphics helperの実機動作・App Sandboxでの描画は未検証です。macOSで再ビルドして、変換ログの `BLACKBOARD_OUTPUT_SIZE_PX` を確認してください。SVGに変換できない場合はPNGになります。`TikZ/数式画像の最終形式` に両者の件数が表示されます。

`Demo/`の原稿は`how_to_use`と`linear_algebra_lecture`だけです。
