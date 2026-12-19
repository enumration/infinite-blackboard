# Infinite Blackboard — Horizontal Layouts (2026-11-30)

TheoremCounters 2026-11-21 を基準にした追加修正。

## 追加機能

- minipage, subfigure, subtable, parbox の横並びを HTML Flexbox で再構成。文章・MathML・表・TikZ を個別に保持する。
- 数値倍の textwidth / linewidth / columnwidth / hsize、pt/cm/mm/in/em/ex 等の静的な長さ、[t]/[c]/[b]、静的な高さ・内部揃え、hfill / hfil / hspace / quad / qquad、入れ子に対応。空行による段落分離も保持する。
- subcaption パッケージの subfigure / subtable 環境、親と子の caption / label / ref / subref / cref などをサポート。通常の図表連番を静的に推定し、新しい .aux の番号を優先。minipage 内の個別 caption および基本的な captionof{figure/table} にも対応。
- 横並びを維持し、幅不足時には局所的な横スクロールを利用。図の倍率調整、figure/subfigure の固定表示を維持。
- how_to_use と linear_algebra_lecture の .tex/.html/.pdf を更新。前者は二列・三列・入れ子・文章と図・小図・小表、後者は一次独立性の比較に使用。

## 例

```latex
\begin{minipage}[t]{.48\textwidth}
文章と数式 $x^2$。
\end{minipage}\hfill
\begin{minipage}[t]{.48\textwidth}
右の文章。
\end{minipage}
```

```latex
% preamble: \usepackage{subcaption}
\begin{figure}
\centering
\begin{subfigure}[t]{.45\linewidth}
左の図\caption{左}\label{fig:left}
\end{subfigure}\hfill
\begin{subfigure}[t]{.45\linewidth}
右の図\caption{右}\label{fig:right}
\end{subfigure}
\caption{比較}\label{fig:both}
\end{figure}
```

subtable は table の中で同様に利用する。`\parbox[t]{.45\linewidth}{文章}` も隣接した箱として配置できる。

## 制約

段落内や tabular/math 内に埋め込まれた任意の parbox、複雑な長さ計算・マクロ、legacy subfigure コマンド、subcaption の特殊な番号書式、図表独自カウンタ、float のページ配置、厳密な baseline alignment は未保証。未解釈の幅には警告を出して 100% にする。狭い画面での自動縦並びは追加していない。.aux のない場合の図表番号は標準的な連番のみ。SVG 経路は前版のまま。今回の生成環境では PNG を使用した。

## 検証

- 新規レイアウト5件、参照・定理番号10件、既存重点回帰8件（計23件）成功。
- 2つのデモを LuaLaTeX で2回ずつコンパイルし、PDF/HTMLを再生成。
- Linux Chromium で HTML を読み込み、横並びの位置・幅・入れ子、個別図のサイズコントロール、小図の固定表示を確認。JavaScript エラーなし。
- macOS 実機、Safari、全既存回帰テストの完走は未確認。
