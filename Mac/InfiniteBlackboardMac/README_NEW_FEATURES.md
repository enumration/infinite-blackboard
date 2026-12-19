# Infinite Blackboard Converter: 参考文献・脚注ポップアップ

既存のmacOSアプリに、BibTeXからの参考文献生成と脚注ポップアップを追加した更新版です。既存のTikZ対応、`pxjahyper`および`dvipdfmx`の画像化時の互換処理、ピン留め、70pt、本文右端位置、折りたたみ、詳細設定は維持しています。

## 1. LaTeXで書く内容

以下のように通常のLaTeXコマンドを記述します。

```latex
\documentclass{ltjsarticle}
\usepackage{natbib}
\begin{document}
関連文献は\citep{oxley2011}を参照する。
\citet{tutte1954}の研究にも言及する。
補足を付ける\footnote{この部分がポップアップに表示される。}。
\bibliographystyle{plainnat}
\bibliography{references}
\end{document}
```

`references.bib`を`talk.tex`と同じプロジェクトフォルダに置きます。`\addbibresource{references.bib}`と`\printbibliography`も読み取り、参考文献はHTMLの最後のReferences節にまとめます。`\nocite{*}`に対応します。

### HTMLでの表示

- `\cite{key}`: 既定では `(著者, 年)`。詳細設定で文章型 `著者 (年)` へ変更可能
- `\citep{key}`: 括弧型 `（著者, 年）`、番号形式なら `[1]`
- `\citet{key}`: 文章型 `著者 (年)`、番号形式なら `著者 [1]`
- 引用のホバーまたはキーボードフォーカスで、書名・掲載誌等をポップアップ表示
- 引用をクリックすると末尾のReferences節の該当文献に移動
- `\footnote{...}`: 脚注番号のホバー、フォーカス、クリック・タップで脚注の内容を表示。数式や強調も対応
- 従来の脚注本文は「脚注一覧」を開けば参照可能（印刷時にも表示）

詳細設定（初期状態では閉じています）に、**引用スタイル**、**`\cite`の形式**、**引用ポップアップのON/OFF**、**脚注ポップアップのON/OFF**を追加しました。設定はHTML閲覧中に反映され、可能な環境ではブラウザに保存されます。標準の引用・脚注ポップアップはネットワークを使用しません。

### 対応範囲と制約

- `.bib`はPandocのBibTeXリーダーで処理し、`.bst`スタイルそのものは再現しません。文献一覧は著者・年・タイトル・雑誌名・出版者などの基本的な形式です。
- `.bib`はプロジェクトフォルダ内である必要があります。既存のApp Sandbox方針は変更しません。
- `\cite`、`\citep`、`\citet`（複数文献を含む）、`\bibliography`、`\addbibresource`、`\nocite`、`\footnote`に対応します。複雑なnatbib/biblatexのオプション、`\footnotemark`と`\footnotetext`の分離、手書き`thebibliography`の完全処理は未対応です。
- 著者名の短縮（3名以上は `et al.` など）は簡易処理です。CSL完全互換の著者・年整形ではありません。
- HTML内の文献リンク（DOI）は外部ページを開く場合がありますが、変換・表示自体にはネットワークを必要としません。

## 2. Macアプリの更新手順

1. 古いアプリを`Command + Q`で終了します。
2. 更新版ZIPを展開し、`InfiniteBlackboardMac`へ移動します。
3. ターミナルで`bash make-app.command`を実行します。Pandocはビルド時にMacにインストール済みのものを組み込みます。
4. `open -n -a "$PWD/dist/InfiniteBlackboard.app"`で更新版を起動します。
5. アプリで`ReferencesFootnotesDemo/talk.tex`のあるフォルダを選択して変換します。
6. TikZを利用するとき、必要に応じて従来どおり「TeX Liveフォルダを選択…」から`/usr/local/texlive/2026`を選択します。

App Sandboxのentitlementsは変更していません。ネットワークアクセス・管理者権限・Full Disk Accessは不要です。`shell-escape`は無効のままです。

## 3. Pythonでの変換

アプリを使わない場合、変換器フォルダの`convert.py`を直接起動できます。

```bash
python3 Resources/converter/convert.py Resources/sample/ReferencesFootnotesDemo/talk.tex
```

Python 3.9以降、Pandocが必要です。Pythonライブラリ`beautifulsoup4`とその依存パッケージはこの配布物に同梱済みです。

## 4. 検証状況

- Python変換器の自動テスト19件に成功しました。
- Chromiumで著者・年と番号の切り替え、引用と脚注のポップアップ、脚注中MathML、個別ON/OFFを確認しました。
- macOS上でのSwiftUIアプリのビルド、App Sandbox内での新機能の実行はこの環境では未検証です。

## 5. `equation*`・`align*`とプロジェクト内の`.sty`（追加）

`equation*`・`align*`のMathML出力を独立ブロックとして扱うように変更しました。数式付きの名前を持つ`proof`の中でも対応します。

LaTeX原稿と同じフォルダ（または下位フォルダ）の`.sty`を`\usepackage{...}`で指定した場合、`\newcommand`・`\renewcommand`・`\providecommand`・`\DeclareMathOperator`など、静的な数学用マクロの定義をHTML変換に取り込みます。複雑なパッケージ実装は処理しません。TeX Liveのパッケージ全体をPandocが解釈するという意味ではありません。

アプリの使用者が選択したプロジェクトフォルダだけを読み、symlinkを介してフォルダ外に移動する`.sty`は自動読み込みしません。App SandboxとEntitlementsは従来のままです。

例：`Resources/sample/math_and_packages.tex`と`Resources/sample/localmath.sty`を同じプロジェクトフォルダに配置して変換してください。
