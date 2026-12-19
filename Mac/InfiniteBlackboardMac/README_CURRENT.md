# Infinite Blackboard Converter — 2026-11-20 統合更新版

この配布版は、最新の変換器とHTML表示機能を統合したソース版です。Macアプリの実行ファイルそのものではありません。

## 更新内容

- `equation*` / `align*` の挿入位置が `<p>` 以外の場合（証明、リスト、任意の `<div>` など）も停止せず、前後の文章の順序を保って復元します。

- 数式内の `\tikz`、`tikzpicture`、`tikzcd`。描画に成功したTikZ入り数式はTeX画像として埋め込み、通常の数式はMathMLのまま維持します。
- `equation*` / `align*` がPandocでMathML化できない場合は原文を保持し、ブラウザのMathJaxで再描画を試みます。未対応数式の完全描画を保証するものではありません。
- 追加のローカル `.sty` に含まれる単純な静的数式マクロを取り込めます。`natbib.sty`などの複雑なパッケージ実装は静的展開しません。
- `\title`中の数式、`\author`中の`\thanks`、`\date{\today}`を処理します。
- 参照先 `.bib` が見つからない場合は警告を出し、可能な範囲で本文の生成を継続します。BibTeXの構文が壊れている場合はエラーになります。
- スクロール、ピン留め、独立メモ、折りたたみ、図サイズ、文字サイズ・本文の右端、配色、数式余白、フォント選択、脚注・引用ポップアップの設定を維持しています。
- アイコンは黒板上の無限大記号「∞」のみとしました。TeXのロゴ文字は使用していません。

## Macアプリ版

1. Xcode Command Line Tools、Python 3、Pandocをインストールします。TikZ変換にはLuaLaTeX／TeX LiveとPNGまたはSVG変換ツールも必要です。
2. `InfiniteBlackboardMac`フォルダで`bash make-app.command`を実行します。`dist/InfiniteBlackboard.app`が生成されます。
3. アプリで原稿フォルダを選択して変換します。TikZ用のTeX Liveファイルが読めない場合は、アプリ内の「TeX Liveフォルダを選択」で実際のインストール先を選んでください。
4. App Sandboxは有効です。Full Disk Access、ネットワーク権限、`shell-escape`は不要です。

## 手動変換版

`Manual`フォルダで、Macでは `python3 tools/convert.py demo/talk.tex`、Windowsでは `py -3 tools\convert.py demo\talk.tex` を実行します。Python 3とPandocが必要です。依存するPythonパッケージは同梱されています。TikZを含む場合はTeX Liveと画像変換ツールも必要です。

## 検証の限界

変換器の自動テスト27件、JavaScript構文検査、TikZ・数式デモのローカルHTML生成を確認しました。macOS上での最新版SwiftUIアプリのビルド・Sandbox実行、Windows実機での動作はこの環境では未検証です。原稿によっては追加のTeXマクロ・クラス依存の調整が必要です。

## 追加：tikz-3dplot と論文クラスのプリアンブル

`tdplot_main_coords` は標準TikZではなく `tikz-3dplot` が提供するキーです。原稿では通常、プリアンブルに `\usepackage{tikz-3dplot}` と、視点を表す `\tdplotsetmaincoords{70}{110}`（角度は例）を指定します。変換器は画像化時に必要なパッケージを読み込み、宣言された角度を引き継ぎます。3Dキーだけがある場合は自動でパッケージを追加しますが、未指定の角度は推測しません。

画像用の一時TeXは図の依存宣言のみを抽出します。元原稿の `\documentclass` や `\address`、`\journal` をそのまま持ち込んで `standalone` と競合させないようにしています。すべての特殊なパッケージ／マクロを自動移植できるわけではありません。

`Demo/HowToUse` には通常のTikZ、数式内TikZ、3D TikZ、数式・本文フォントを一つにまとめています。

## 2026-11-20 追加修正：3D TikZ と一時描画用プリアンブル

- `tdplot_main_coords` を検出した際、描画用TeXに `tikz-3dplot` がなければ補います。`\tdplotsetmaincoords{角度}{角度}` による視点指定（プリアンブルまたは図の直前の本文）を優先し、角度を勝手に決めません。
- TikZに必要なパッケージ・`\tikzset`・`\usetikzlibrary`・静的数式マクロを取り出し、元原稿の `\documentclass` や `\address`、`\journal` を描画用の `standalone` 文書に持ち込みません。
- `Demo/TikZ3D/` と `Demo/HowToUse/` に記述例を追加しました。
- プロジェクトの原稿が未提供のため、原稿固有のすべてのTikZマクロとの互換性までは検証できません。

## 追加修正：TikZの数学演算子と図の可読性

- 論文中の `\DeclareMathOperator{\Im}{\mathrm{Im}}` は、元の原稿を編集せず、TikZ画像生成用の一時プリアンブルだけで既存の `\Im` の衝突を回避します。`\renewcommand{\thethmAref}{A}` のように、元クラスに存在しても `standalone` では存在しない命令も、一時文書の中で `\newcommand` にフォールバックします。
- TikZ画像はMac版では、CoreGraphicsベースの `blackboard-pdf-render` helperで既定220DPI（設定により変更可能）のPNGとして画像化します。MacでPopplerの`pdftocairo`が検出される場合はそちらが優先されます。両方使えない場合の `sips` は低解像度になる可能性があるため、更新版のhelperを推奨します。
- HTMLの「図の大きさ」では100%のときに画面幅内へ収め、100%より大きいときには図の縮小上限を解除し、横スクロールで詳細を確認できます。縦長の図に適用されていた画面高の制限を解除しました。
- 完全なLaTeX実行環境の再現ではなく、TikZ描画用に必要なプリアンブル宣言を選択して引き継ぎます。独自クラス・複雑な条件分岐・特殊マクロは引き続き個別調整が必要な場合があります。



## 2026-11-20 数式・図・メモ・proofの修正

新しい修正および70 ptでの検証結果は、配布ルートの`RELEASE_NOTES_20261120_MathImageMemo.md`に記載しています。

---
# 2026-11-20 マトロイドと数え上げ 実原稿ベース更新

## TikZ / PDF / PNG
- `standalone` の `varwidth` 指定が広い図の右端を切る問題を修正。独立図の一時文書では `border=18pt` とし、SVG/PNG上の外側の日本語文字・矢印に安全余白を残す。
- 一時文書だけでページ設定用パッケージ（geometry等）を除外。TeX原稿は変更しない。
- PDFの正しいcrop領域を高DPI（PNG: 最大で実効600/1200dpi）でレンダリング。画像の空白を機械的に拡大して文字が小さくなる方式は不採用。
- 独立図は元のPDF寸法に由来する `em` サイズを使用し、画面幅94%を上限とする。表示倍率は保存可能。
- 日本語を含む一時TikZ描画には、LuaLaTeX + luatexja を利用する（TeX Liveが別途必要）。

## 表・数式・参照
- `\hline`, 連続 `\hline`, `\cline`, `|`, `\shortstack` を復元する表変換を追加。
- `\kbordermatrix` と `equation*` 内の `tabular` は、一時TeXを直接LuaLaTeXでPDF化し、PNGにする。原稿は保持。
- `\Im` のTeX上の再宣言とPandoc変換を分離。
- `\ref`, `\eqref`, `\autoref`, `\cref`, `\Cref`, `\zcref`, `\nameref`, `\pageref` 等の基本的なリンクを生成。ただしzref-cleverと完全同等の表示文法ではない。
- gather/casesのMathML処理を回帰テストに追加。

## 検証
- 変換器共通のPythonテスト43件成功（Linux, Python, Pandoc, LuaLaTeX, Poppler）。
- ユーザー原稿 `マトロイドと数え上げ.tex` と併せて `kbordermatrix.sty`・`reference.bib` を使いHTML生成完了。
- 実原稿のHTML: 定理等65件、証明・詳細9件、埋込画像6件、TikZ由来14件、参考文献24件。
- 図1（基・独立集合・全域集合などのラベル）を生成PNGで目視確認。
- 既存の `c|ccc` に末尾空列があり、ログで知らせたうえでHTML表示から省略。
- `\footnote`（数式内）と `\colorbox` を含む数式2箇所はMathJax fallback。完全描画は別途確認が必要。
- macOS SwiftUIビルドとSandbox実機は未検証。
