# Infinite Blackboard — 2026-11-20 修正版（70 pt・数式・図・proof・メモ）

## 実装した修正

- **インラインTikZ**: 独立TikZの最小幅拡大とは切り離し、10 ptで組まれるstandalone TeX画像の幅をHTMLのemへ換算。本文を12–70 ptに変更すると、文中の画像も文字とともに拡大。PNGの場合、インラインTikZを最大1200 DPIで高精細化（必要環境での高DPI処理）。常に画面いっぱいへ拡大する仕様ではありません。大きな図では表示域に応じた縮小が生じ得ます。
- **独立TikZ**: 画面幅94%を「図の大きさ」100%に設定し、PDFベクトルをおおむね2400px幅でPNG化。縦横比と画像全体を保持。極端に縦長のPDF等ではメモリ制限が適用されます。
- **未変換数式**: Pandocが拒否する `\relax` を数式用変換コピーでのみ除去。残りの不明なTeXマクロは同梱MathJaxでfallbackを試行。
- **大型演算子**: MathMLの `\bigoplus`、`\sum` 等に `largeop=false` を指定し過大な自動拡大を抑制。
- **数式中のtabular**: `equation*`内の `\begin{tabular}` と `\multicolumn` / `\cline` はMathJaxでは解釈できないため、TeX→PDF→PNGでブロック全体を描画。変換失敗時には元のTeXを残し警告する。
- **proof折りたたみ**: ネストしたemの外側をsummaryに移動しないよう修正し、proof本文が細い縦列に折れる不具合を防止。
- **メモの数式二重表示**: 編集欄とレンダリング欄を排他的に表示。MathJaxのassistive MathMLは視覚的に隠し、アクセシビリティ情報として維持。

## 確認したこと

- Python自動テスト **39件成功**。
- Chromiumで**20 pt→70 pt**の実設定スライダ操作を試し、インラインTikZ表示幅の変化を確認（約136px→478px、倍率3.5）。実測PNGは1200 DPI。
- Chromiumで `tabular` 数式画像が表示され、MathJaxのフォールバックが表示されないことを確認。
- 独立TikZの幅、MathML大型演算子、メモの編集・表示切替、proofのDOM構造を確認。

## 対応範囲と制約

- Mac用配布物は**SwiftUIソースとビルドスクリプト**です。macOS上のビルドとSandboxの実機動作は未検証です。
- `tabular`を含む全ての複雑な数式や、任意の独自document classとパッケージに対する完全な互換性は保証しません。
- 大型画像は単独HTMLのファイルサイズを増加させます。生成済みHTMLのCSS/JSは自動更新されないので、手元の原稿は新しい変換器で再変換してください。
- 最終ZIPの `.blackboard-tikz-cache` とPythonの `__pycache__` は除外してあります。変換時には必要に応じて自動再生成されます。
