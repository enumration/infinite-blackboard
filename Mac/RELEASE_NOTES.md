# Infinite Blackboard — TikZ 3D修正版 (2026-11-20)

3つの配布物：Mac（ビルド用ソース）、Manual（Python手動変換器）、Demo（HTML・LaTeX・PDF・How to use）。

主な変更点：
- `tdplot_main_coords` が必要とする `tikz-3dplot` を一時描画時に読み込む。
- `\tdplotsetmaincoords{θ}{φ}` の視点を維持する。パッケージの明示がなくても図の描画側で補う（元原稿には加筆しない）。角度の指定がない場合は警告する。
- TikZ描画用の一時プリアンブルでは、必要な宣言だけを抽出する。改行入りの `\documentclass`、論文固有の `\address`、`\journal` 等を再利用しない。
- 従来の数式環境の柔軟な挿入位置、`equation*`/`align*`未変換時のfallback、メモ、参考文献、引用・脚注ポップアップ、フォント設定を維持。
- `Demo/HowToUse/` にTikZ・数式・フォントと新規3D図の説明を追加。PDFは14ページ。
- App Sandboxの権限設定は変更しない。ネットワークや `shell-escape` は変換時に不要。

検証：Python自動テスト27件、JavaScript構文検査、3D図・HowToUseのHTML変換、デモPDFのLuaLaTeXコンパイル。Mac実機とWindows実機は未検証。

注意：一般のTeX文書に含まれる任意のパッケージ・クラス依存の図を完全に再現できるわけではありません。

## SVG・cases* 更新 (2026-11-20)
SVGはpdf2svg、Popplerのpdftocairo（-svg）、Inkscapeのいずれかで変換できます。利用できない場合は、変換を停止せずPNGへ自動切替します。Macアプリでは同梱のCoreGraphics helperがPNGの高解像度描画を担当します。sipsしかない手動環境では画質制限があります。mathtoolsのcases*とdcases*は、text modeの条件欄にある$...$がPandocに分割されないよう保護し、元TeXのPDF描画を行います。
