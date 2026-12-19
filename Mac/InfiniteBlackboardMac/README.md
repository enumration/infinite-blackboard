# 2026-11-30 横並びレイアウト対応

minipage・subfigure・subtable・parbox の横並びに対応しました。詳細・制約・検証は [今回のリリースノート](RELEASE_NOTES_Layouts_20261130.md) を参照してください。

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

## 2026-11-20 追補：`equation*` / `align*` の段落外配置エラー修正

PandocのHTMLでは `equation*` / `align*` の一時的な目印が、`<p>`以外（証明・箇条書き・独自環境の `<div>`・装飾付き要素など）に現れる場合があります。従来の `equation*の挿入位置が段落外` / `align*の挿入位置が段落外` エラーを修正し、**数式と前後の文章の順序を維持してブロックを復元**するようにしました。

この修正に加えて、未変換数式のTeX原文フォールバック、見つからないBibTeXの警告続行、数式内TikZ対応、`natbib.sty`のような大きなパッケージの静的マクロ誤取り込み回避、タイトルの数式・`\thanks`・`\today`、本文・数式のフォント切替を統合しています。実際の原稿固有のTeXマクロや`.sty`には未対応の場合があります。

- **Mac版**: `InfiniteBlackboardMac`内で `bash make-app.command` を実行し、**更新版アプリを再起動**してください。古い `.app` を起動したままでは修正されません。
- **Manual版**: `Manual`フォルダで `python3 tools/convert.py demo/talk.tex`（Windowsは `py -3 tools\convert.py demo\talk.tex`）。
- **Demo版**: `Demo/HowToUse/talk.html`（全般的な操作説明とTikZ・数式・フォント）、`Demo/MathPlacement/talk.html`（段落外の数式の配置例）。HTMLファイルは単独で開けます。

今回のリリースの自動テストは **25件**です。LinuxでのPython/Pandoc/LuaLaTeXの検査は実施していますが、Mac実機上の最新版アプリのビルド・Sandbox実行、提供されていない個々の原稿での再現確認は未実施です。

---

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


---

## 以前の更新履歴と技術的な説明

# 更新：TikZ描画時の `hyperref` / `dvipdfmx` 衝突を修正

### 対象となるエラー

```text
Package hyperref Error: Wrong DVI mode driver option `dvipdfmx',
because pdfTeX or LuaTeX is running in PDF mode.
```

TeX原稿を`(u)pLaTeX`と`dvipdfmx`でPDF化するために`\usepackage[dvipdfmx]{hyperref}`などを指定している場合、従来は、そのオプションをTikZ図の独立したLuaLaTeXコンパイルにも引き継いでいました。LuaLaTeXはPDFモードで実行されるため、`hyperref`が衝突します。

**本版では元の `.tex` を変更せず、TikZ画像を生成する一時プリアンブルだけを調整します。** `\usepackage[dvipdfmx,unicode]{hyperref}` → `\usepackage[unicode]{hyperref}`のように、PDFモードと非互換のdriver指定だけを外し、その他のパッケージオプション・`\newcommand`・`\usetikzlibrary`などは維持します。`\PassOptionsToPackage{dvipdfmx}{hyperref}`にも対応します。通常のLaTeXコンパイル用の原稿は従来どおりです。

変更があった場合、変換ログに次のように表示されます。

```text
TikZ: 一時描画用プリアンブルからPDFモード非互換のdriver指定を1 件除外しました（元の.texは変更しません）。
```

### 更新手順

1. 以前のInfinite Blackboard Converterを終了します。
2. このZIPを解凍し、`InfiniteBlackboardMac`フォルダで`bash make-app.command`を実行します。
3. `open -n -a "$PWD/dist/InfiniteBlackboard.app"`で新しくビルドしたアプリを起動します。
4. `TeX Liveフォルダを選択…`で必要に応じて`/usr/local/texlive/2026`を選び、同じ原稿を変換します。
5. ログに`driver指定を...件除外しました`が出るか、TikZ画像が生成されるか確認します。

### 制約と検証

- `\usepackage`・`\RequirePackage`・`\PassOptionsToPackage`で指定された典型的なdriverオプションに対応します。特殊なマクロ経由でdriverを直接指定する場合や、PDFモード非対応のパッケージが使われる場合は追加対応が必要です。
- `-no-shell-escape`、App Sandbox、その他の権限設定は変更していません。
- 本版の変換器テスト14件は成功し、`dvipdfmx`指定入りの最小例をLuaLaTeXでTikZ画像化できることを確認しています。ただし、利用者の実際の原稿とmacOS上のApp Sandbox内での実機検証はまだできていません。

---

# 更新：TeX Live 2026の`texmf.cnf`・`lualatex.fmt`が見つからない場合

### 対象となるエラー

```text
TikZ: TeX engine = .../InfiniteBlackboard.app/Contents/MacOS/lualatex
I can't find the format file `lualatex.fmt'!
warning: kpathsea: configuration file texmf.cnf not found ...
mktexfmt: Operation not permitted
```

これはTeX Liveがインストールされていないことを意味しません。以前のアプリでは`lualatex`本体のみをアプリに取り込み、`TEXMFCNF`を`$TEXMFROOT/texmf-dist/web2c`へ固定していたため、移動した実行ファイルから必要な設定とフォーマットを参照できない場合がありました。

**今回の更新内容**

- ビルド時に`kpsewhich -all texmf.cnf`を実行し、TeX Live本体配下の実在する設定ファイルを`Contents/Resources/texlive-cnf/`に取り込みます。ユーザー固有の設定ファイルは取り込みません。
- ビルド時に`kpsewhich -format=fmt lualatex.fmt`でフォーマットを取得し、`Contents/Resources/texlive-formats/lualatex.fmt`へ取り込みます。
- 変換実行時は**組み込んだ設定ファイルとフォーマットのパス**を`TEXMFCNF`、`TEXFORMATS`へ明示して起動します。元のTeX Liveのパッケージ群はMacに残して参照します。
- Sandboxが`/usr/local/texlive/2026`のファイル読み込みを拒否する場合に備え、利用者が明示的にTeX Liveフォルダを選択する機能を追加しました。アクセス許可を永続保存しません。
- `texmf.cnf`・`lualatex.fmt`を参照できないときのエラーを、原稿のTikZプリアンブルの問題と区別します。

### 更新手順

1. 古いアプリを`Command + Q`で終了します。
2. このZIPを解凍し、`InfiniteBlackboardMac`フォルダをターミナルで開きます。
3. ターミナルで次のコマンドを実行します。

   ```bash
   /Library/TeX/texbin/lualatex --version
   /Library/TeX/texbin/kpsewhich -all texmf.cnf
   /Library/TeX/texbin/kpsewhich -format=fmt lualatex.fmt
   ```

   最後のコマンドが空欄なら、TeX Live本体側で`lualatex.fmt`が未生成の可能性があります。まずターミナルから通常の`lualatex`によるLaTeXコンパイルが成功するか確認してください。
4. `bash make-app.command`で再ビルドします。`TeX設定:`および`TeXフォーマット:`の取り込みログが表示されることを確認します。
5. 新しいアプリを`open -n -a "$PWD/dist/InfiniteBlackboard.app"`で起動します。
6. `how_to_use/talk.tex`または`linear_algebra_lecture/talk.tex`をHTMLに変換します。
7. **TeXパッケージのアクセスが拒否された場合だけ**、アプリの「TeX Liveフォルダを選択…」から`/usr/local/texlive/2026`を選んで再試行します（Finderの移動ダイアログで`Command + Shift + G`を使えます）。

### 権限と注意点

App Sandboxとネットワーク不可の設計は従来どおりです。entitlementsは`com.apple.security.app-sandbox`と`com.apple.security.files.user-selected.read-write`の2項目から増やしていません。TeX Liveのフォルダ選択は**任意**で、アクセスは変換中だけ保持します。ただし、既存の`user-selected.read-write`権限は選択したフォルダに対してOS上の読み書き権限を与えるため、アプリの実装で書き込みを行わないことと権限そのものがread-onlyであることは異なります。権限はアプリ側で拡大しませんが、読み取り専用の権限への完全分離は今後の改善課題です。

`texmf.cnf`と`lualatex.fmt`をコピーしても、TeX Live本体の数多くのパッケージ・フォントは引き続き必要です。これらにSandboxからアクセスできない場合は、フォルダの明示的選択が必要になります。また、macOS実機でのSandbox内TikZ実行は、この環境ではテストできていません。成功を保証するものではなく、同じエラーや新しいエラーが出たら変換ログ全体を確認してください。**TeX Liveの再インストールやSandboxの無効化は必要ありません。**

---


## コンパクトな表示設定と詳細設定（2026年11月更新）

HTML左上の「文字サイズ・本文幅」では、**本文の文字サイズ**、**ピン全体の文字サイズ**、**本文の右端位置**の3項目だけを直接操作できます。

同じパネル内の **「詳細設定（配色・数式の余白）」** は初期状態で閉じています。クリックして展開すると、暗色・明色の切替、背景色・文字色・強調色、独立行の数式の上下余白と、それぞれの初期化ボタンが現れます。追加する設定項目も原則この詳細設定に配置します。従来の設定値は保持され、詳細設定を閉じても値は初期化されません。

# 更新：数式と文字の間隔（MathML）

- 表示設定に **「独立行の数式の上下余白」** を追加しました。0.40〜1.80 em、初期値0.70 emです。本文とピンそれぞれの文字サイズに比例します。
- 独立行の数式には上下 padding も追加し、段落内での margin の相殺を軽減します。
- インライン数式の左右には 0.075 em の間隔を確保し、本文の行間を 1.82、ピンの行間を 1.85 に調整しました。
- 特定の数式が近すぎる場合は、設定値を 1.20〜1.50 em などへ変更できます。
- 変更はHTMLを生成するCSS/JavaScriptに反映されます。**既存のHTMLは変換し直す必要があります。**
- `make-app.command`で再ビルドしてください。App Sandbox権限・Pandoc/LuaLaTeXのhelper構成に変更はありません。

---

# TeX Live 2026対応・TikZ描画と本文幅の更新

## 重要：TeX Live 2026をインストールした後は再ビルドが必要です

旧版のアプリでは`lualatex`の実行ファイルを`shutil.which()`で探していました。MacTeXを導入済みでもApp Sandbox内では検出できず、「TikZ描画にはlualatexが必要です」と表示されることがあります。PandocやPythonを再インストールする必要はありません。

この版では以下の処理を追加しました。

- ビルド時に、インストール済みの`lualatex`実行ファイルを`Contents/MacOS/lualatex`へコピーし、アプリのSandboxを継承するhelperとして署名します。**TeX Live本体のパッケージはコピーしません**。
- `kpsewhich -var-value=TEXMFROOT`でTeX Live本体の場所を記録します。実行時はそのパッケージ群を参照するため、MacTeX自体は引き続き必要です。
- TeX/font cache、作業用一時ファイルはアプリのSandboxコンテナ内に保存します。
- PNG生成には`pdftocairo`があればビルド時にコピーします。なければmacOS標準の`/usr/bin/sips`を使います（画質や解像度が異なる場合があります）。
- HTMLの「文字サイズ・本文幅」に、本文の右端位置（45〜100%）を調整するスライダーを設けました。左端の位置は固定したまま本文を広げられます。

## Macでの手順

1. 現在のInfinite Blackboard Converterを完全に終了（Command + Q）する。
2. このZIPを展開し、`make-app.command`のある`InfiniteBlackboardMac`フォルダをターミナルで開く。
3. `lualatex --version`を実行して`TeX Live 2026`を確認する。`kpsewhich -var-value=TEXMFROOT`も確認する。
4. `bash make-app.command`でビルドする。出力に`TeX Live helperの取り込み元:`があることを確認する。
5. `ls -l dist/InfiniteBlackboard.app/Contents/MacOS/lualatex`でアプリ内の実行ファイルを確認する。
6. `open -n -a "$PWD/dist/InfiniteBlackboard.app"`で新しいアプリを明示的に起動する。
7. デモの`talk.tex`を変換する。既存HTMLには新しい幅設定は自動反映されないため、再生成が必要。

実行ログには、例として`TikZ: TeX engine = .../Contents/MacOS/lualatex`と表示されます。`TikZ: image export = ... (sips)`または`(pdftocairo)`が続きます。

## セキュリティ・未検証事項

App Sandbox本体のentitlementsは従来と同じ、`app-sandbox`と`files.user-selected.read-write`のみです。Pandoc・LuaLaTeX・Popplerのhelperは、`app-sandbox`と`inherit`のみで署名します。ネットワーク、Full Disk Access、管理者権限の追加はありません。シェル経由の任意コマンド実行やLaTeXの`shell-escape`は有効にしていません。

**重要：macOS実機でのSandbox内のTikZ変換は、ここでは未検証です。** Linux上ではコピーしたLuaLaTeX実行ファイルと別置きのTeX Liveツリーの組み合わせによるTikZコンパイルを検証しました。Macでエラーが継続する場合は、ログの「TikZ: TeX engine =」以降とエラー全文を確認してください。TeX Liveを繰り返しインストールする必要はありません。

---

# 修正版：内蔵beautifulsoup4の欠落を修正

この版では、先のアプリに含まれていた`bs4`/`soupsieve`の不完全な収録（`__init__.py`およびサブモジュールが欠落）を修復しました。`beautifulsoup4` 4.14.3、`soupsieve` 2.8.4の**純Pythonファイル一式**を`Resources/converter/vendor/`へ同梱しています。`typing_extensions.py`も同梱済みです。**Pythonにpipで追加インストールする必要はありません。**

## 更新手順

1. 旧アプリを終了（Command + Q）。
2. このZIPを展開し、`make-app.command`のある`InfiniteBlackboardMac`へ移動。
3. ターミナルで`bash make-app.command`を実行。
4. 生成された`dist/InfiniteBlackboard.app`を起動する。すでに`/Applications`などへ旧版を置いている場合は、その旧版を終了して置き換える。
5. 以前失敗した`linear_algebra_lecture/talk.tex`を再変換する。

## 組み込み確認

ビルド元フォルダで以下が存在することを確認してください。

```bash
ls Resources/converter/vendor/bs4/__init__.py
ls Resources/converter/vendor/soupsieve/__init__.py
```

ビルド成功後は、アプリ内部にも存在します。

```bash
ls dist/InfiniteBlackboard.app/Contents/Resources/converter/vendor/bs4/__init__.py
```

Pythonからパッケージを単独で確認するときは、ビルド元フォルダで以下を実行できます。

```bash
PYTHONPATH="$PWD/Resources/converter/vendor" \
  /Library/Frameworks/Python.framework/Versions/Current/bin/python3 -S \
  -c 'from bs4 import BeautifulSoup; print(BeautifulSoup("<p>OK</p>", "html.parser").p.text)'
```

`OK`と表示されれば内蔵パッケージの読み込みに成功しています。コマンドの`-S`は通常のsite-packagesを読み込まないため、内蔵パッケージそのものを検証できます。

## セキュリティ

App Sandboxの権限は以前のままで、追加のファイル・ネットワーク権限はありません。`pip install`、`sudo`、Sandbox解除、Full Disk Accessは不要です。Python実行部分は既存方式を維持しており、Macでの実機動作についてはご使用の環境での再確認が必要です。

---

# 今回の更新：70 pt・全画面時の左余白・固定専用 `pinbox`

- HTML左上の「文字サイズ・本文幅」で**本文 12～70 pt**を設定できます。本文・数式・見出しが拡大されます。
- フルスクリーンで本文が中央寄せにならず、左からおおむね20～52 px程度で始まります。右側の目次用の領域は残しています。
- 新しい固定専用環境 `pinbox` により、**普通の本文・数式・画像をひとまとまりでピン留め**できます。
- 追加権限はありません。Pandocのアプリ内組み込み、Sandbox設定は前版を維持しています。

## `pinbox` の書き方

LaTeX原稿のプリアンブルで定義します（PDFにも通常コンパイル可能）。

```latex
\newenvironment{pinbox}[1][固定メモ]
  {\par\medskip\noindent\textbf{#1}\par\begingroup}
  {\par\endgroup\medskip}
```

本文では、タイトルと任意のラベルを指定します。

```latex
\begin{pinbox}[よく使う公式]\label{pin:formula}
次の恒等式を参照する。
\begin{equation}
(a+b)^2=a^2+2ab+b^2.
\end{equation}
\end{pinbox}
```

- 手動固定：HTMLの `pinbox` 右上にある「固定」をクリックします。`\label` は不要です。
- 自動固定：`\label{pin:formula}` を付けて、独立した行に `\pin{pin:formula}` と `\unpin{pin:formula}` を記述します。PDFでは `\pin`/`\unpin` は空命令として宣言してください。
- `\label` は `\begin{pinbox}` と同じ行か、**次の行**に配置してください。タイトルは数式・複雑なマクロを含まない短い文字列を推奨します。
- `pinbox` は節の境界をまたがないでください。TeXのプリアンブルで定義しただけではHTMLに固定機能は出現しません。**更新した変換器を使用してください。**
- 従来の手動固定8種類に `pinbox` が加わり、**全9種類**になりました。

## 更新方法

1. 新しいZIPを展開します。
2. `InfiniteBlackboardMac` フォルダで `bash make-app.command` を実行します。
3. 成功したら `dist/InfiniteBlackboard.app` を起動します。既存版のアプリを置き換える場合はアプリを終了してからコピーしてください。
4. **既存の `talk.html` は再変換**してください。CSS・JavaScriptがHTML内に埋め込まれているため、原稿を更新するだけでは表示に反映されません。

---

# 表示更新：本文70 pt・左寄せレイアウト

- HTML右上でなく**左上「文字サイズ・本文幅」**を開き、本文を12〜70 ptで設定できます（従来の26 pxに近い初期値20 pt）。
- 全画面時にも本文の開始位置を左端から約30〜52 pxへ寄せ、右側の目次・ピン領域を確保します。
- 過去に生成したHTMLは新バージョンで再変換してください。
- **既存のMacアプリ自体を移動するだけでは更新されません。** このソースをMacで `bash make-app.command` して新しい `.app` を作成してください。
- 権限・Sandbox設定、組み込みPandocの仕組みは前のPandoc修正版から変更していません。

---

# Infinite Blackboard Converter — Pandoc検出修正版（macOS）

この修正版は、端末で `pandoc --version` が正常でも App Sandbox 内で
「Pandocが見つかりません」となる問題に対応するため、**ビルド時にインストール済みの
Pandocをアプリ内へコピー**する構成です。アプリ実行時に `/usr/local/bin/pandoc` に
アクセスする必要がなくなります。**App Sandboxは無効にしません。**

## インストールとビルド（Python・Pandocインストール済みのMac）

1. このZIPを解凍します。
2. ターミナルで、解凍した `InfiniteBlackboardMac` フォルダへ移動します。
3. `command -v pandoc` を実行します。`/usr/local/bin/pandoc` と表示されれば準備済みです。
4. 以下を実行してビルドします。

```sh
bash make-app.command
```

5. 次で起動します。

```sh
open dist/InfiniteBlackboard.app
```

6. アプリで講演原稿のフォルダを選択し、`talk.tex` を変換します。

**重要:** このZIPはソースのみです。アプリ内部にコピーするPandocはMacの
`/usr/local/bin/pandoc`（または `command -v pandoc` で見つかる実行ファイル）を
使用します。Pandocを後で更新した場合は再ビルドが必要です。

## 権限

アプリ本体の権限は従来のままです。

- `com.apple.security.app-sandbox`
- `com.apple.security.files.user-selected.read-write`

内蔵Pandoc helperはAppleのガイドに従い以下の2つだけを持ちます。

- `com.apple.security.app-sandbox`
- `com.apple.security.inherit`

ネットワーク、Full Disk Access、カメラ、マイク、位置情報の権限は追加しません。

署名内容は以下で確認できます。

```sh
codesign -d --entitlements :- dist/InfiniteBlackboard.app
codesign -d --entitlements :- dist/InfiniteBlackboard.app/Contents/MacOS/pandoc
```

App Sandbox内での外部Python・TeXプロセスの動作は実機で未検証です。
本修正でPandoc検出が改善しても、別のSandbox制約が残る可能性があります。
その場合はアプリの「変換ログ」を確認してください。

## ライセンス

PandocはGPL-2.0-or-laterです。Pandoc本体はソースZIPには含めず、使用者のMac上に
すでにインストールされた実行ファイルをローカルでコピーします。
アプリを第三者へ再配布する場合はPandocのライセンス等の条件を確認してください。
<https://github.com/jgm/pandoc>

---

# Infinite Blackboard Converter — macOS アプリ版（ソース一式）

LaTeX講演原稿を、縦に連続する「巨大な黒板」型HTMLへ変換するmacOS用SwiftUIアプリです。定理・定義・図の固定表示（ピン）、ピンのドラッグ移動とサイズ変更、目次、数式（MathML）、TikZ、証明やsection/subsectionの折りたたみを、以前の変換器から継承します。

**このZIPには、macOS上で実行するためのソースとビルドスクリプトを含みます。実行可能な `.app` は同梱していません。** 制作環境はLinuxのため、macOS向けSwiftUIバイナリのビルドとApp Sandboxの実機検証はまだ行っていません。Python変換部分はLinux上で検証済みですが、Mac固有の依存ツール／Sandboxの動作はMac上で確認してください。

## 1. 権限と個人情報

アプリは`App Sandbox`を利用します。entitlementsは次の2つだけです。

```xml
<key>com.apple.security.app-sandbox</key><true/>
<key>com.apple.security.files.user-selected.read-write</key><true/>
```

- **ファイル:** ファイル選択ダイアログで明示的に指定した**プロジェクトフォルダ**を、その変換作業に限り読み書きします。分割原稿の`\input`やPNG/SVG画像もこのフォルダの中に置いてください。
- **HTMLの保存:** 選択した原稿と同じ場所に、同じベース名の`.html`を出力します。既存ファイルへの上書き前に確認します。
- **ネットワーク:** アプリにnetwork-client/server entitlementを与えておらず、アプリ自身にアップロード・自動更新・テレメトリー・ネットワークリクエスト処理はありません。
- **その他:** Full Disk Access、管理者権限、カメラ、マイク、位置情報、連絡先、Apple Events、ログイン項目を要求しません。
- **許可の保存:** security-scoped bookmarkを保存しません。アプリを再起動したときはフォルダの再選択が必要です。
- **外部コマンド:** Python、Pandoc、TikZの場合はLuaLaTeXやPopplerをローカルで実行します。`/bin/sh`、AppleScript、`sudo`などは呼びません。Pythonが子プロセスとして起動するツールもmacOSのSandbox制約を引き継ぐ設計です。

**注意:** 「フォルダを選ぶ」ことは、その配下の他のファイルへのアクセスも認めることです。最小限にするには**講演1本ごとに専用フォルダ**を作り、そのフォルダだけを選んでください。

HTMLをブラウザで開く操作は使用者の明示操作です。ブラウザの権限はアプリとは別です。信頼できないTeXファイルには任意のTeX/Lua処理や外部参照が含まれる可能性があるため、自分で管理している原稿を変換してください。

## 2. 準備

対応目標: **macOS 13以降**（Apple Silicon / Intel）。

**アプリをビルドするMac:** XcodeまたはXcode Command Line Tools（Swift compiler、macOS SDK、`codesign`）を用意してください。CLI toolsが未導入の場合、ターミナルで`xcode-select --install`を実行できます。インストール作業はアプリからは行いません。

**変換に必要なローカルツール:** 

- **Python 3.9以上**（Pythonライブラリ`beautifulsoup4`、`soupsieve`、`typing_extensions`はアプリ内に同梱しているため別途`pip install`は不要）
- **Pandoc**
- **TikZを使用する場合のみ:** LuaLaTeX（MacTeX/TeX Live、`standalone.cls`とTikZを含むもの）、PNGの場合は`pdftocairo`（Poppler）、SVGの場合は`pdf2svg`、`pdftocairo -svg`またはInkscape（未導入時はPNGへ自動切替）

Homebrewをすでに利用している場合の例:

```bash
brew install python pandoc poppler
# SVGにする場合（任意）
brew install pdf2svg
```

TeX環境の導入は別途必要です。**アプリ自身が依存ツールをダウンロード・インストールすることはありません。** 対応する実行ファイルを標準的なインストール場所（`/opt/homebrew/bin`、`/usr/local/bin`、`/Library/TeX/texbin`など）から検索します。

## 3. アプリのビルド

1. このZIPを解凍します。
2. ターミナルで解凍先の`InfiniteBlackboardMac`フォルダに移動します。
3. 次を実行します。

```bash
bash make-app.command
```

ビルドが成功すると次のファイルができます。

```text
dist/InfiniteBlackboard.app
```

`InfiniteBlackboard.app`をFinderから起動してください。ビルドはローカルで行われ、Apple Developer Programへの登録やアプリのネット送信は必要ありません。ビルドスクリプトは`codesign`の**ad-hoc署名**を使用します。**Developer ID署名およびApple公証を施した配布版ではありません。** 他のMacに配布する場合は、macOSのGatekeeperに関係する追加手続きが必要になることがあります。

> `.app`の実機コンパイルは未検証です。macOSまたはXcodeのバージョンによるビルドエラーが出る場合は、ログに従って調整が必要です。

## 4. 使い方

1. 原稿用フォルダ（例:`~/Documents/my_lecture/`）に`talk.tex`、分割原稿、画像をまとめます。
2. アプリを開いて「**フォルダを選択…**」から`my_lecture`を選択します。
3. プルダウンから変換する`.tex`を選択します。フォルダ配下のサブフォルダも検索します（上限300件、隠しファイルやsymlinkはスキップ）。
4. TikZの埋め込み形式を選択します（既定PNG）。
5. 「**HTMLに変換**」を押します。生成したファイルがあれば、「**生成HTMLを開く**」でブラウザ表示できます。

出力先は入力原稿と同じフォルダの同名HTMLです。

```text
my_lecture/
├── talk.tex
├── sections/
│   └── background.tex
├── figures/
│   └── graph.png
├── .blackboard-tikz-cache/  # TikZを使用した場合のキャッシュ
└── talk.html               # 変換結果
```

別のプロジェクトでの利用時も、操作は同じです。HTMLにはCSS・JS・画像を埋め込むので、完成したHTMLを単独で共有できます。

## 5. サンプル

`Resources/sample/`に`talk.tex`と`tikz_demo.tex`が付属します。サンプルフォルダを**書き込み可能な場所にコピー**してから、アプリでそのコピー先を選んでください。アプリのバンドル内の原稿は読み取り用です。

## 6. 技術的な設計

- GUI: `App/InfiniteBlackboardApp.swift`（SwiftUI + AppKit）
- 権限: `App/Entitlements.plist`（2項目のみ）
- アプリ構築: `make-app.command`（macOSで`swiftc`して`.app`を作り、entitlements付きでローカル署名）
- LaTeX→HTML: `Resources/converter/convert.py`（Pandoc + BeautifulSoup、MathML、目次・ピン・折りたたみ）
- Web表示: `Resources/converter/style.css`、`controls.js`
- 内蔵Pythonライブラリ: `Resources/converter/vendor/`
- 権利表示: `ThirdPartyNotices/`

アプリはシェルを経由せず`Process`の引数配列でPythonを起動します。実行環境から不要な環境変数を引き継がないよう環境変数を明示しています。原稿のパスは引数として渡され、シェル文字列として評価されません。`--project-root`により`\input`や画像のフォルダ外参照を拒否し、TikZコンパイルには`-no-shell-escape`を指定します。外部TeXコマンドやフォント設定のSandbox依存はMac上で要確認です。

フォントキャッシュ等のため、アプリ固有のApplication Support領域を使用する場合があります。これはSandbox内の領域です。設定ファイルや原稿自体をクラウドへ送る処理はありません。

## 7. Sandbox権限の確認

ビルド後、次のコマンドで署名に含まれるentitlementsを確認できます。

```bash
codesign -d --entitlements :- dist/InfiniteBlackboard.app
```

`com.apple.security.app-sandbox`と`com.apple.security.files.user-selected.read-write`以外が付いていないことを確認してください。アプリ実行中のSandbox状態はアクティビティモニタでも確認できます。

## 8. 既知の制約

1. **Mac上での未検証:** 開発環境がLinuxのため、SwiftUIのビルド・外部プログラム実行に対するSandbox挙動・MacTeXのフォント読み込みを実機でテストできていません。初回利用時は付属サンプルで動作を確認してください。
2. **任意のTeXを完全変換するわけではない:** Pandocが構造を理解できるLaTeXを対象とし、独自マクロや一部の環境は追加対応が必要です。
3. **TikZ:** `tikzpicture`は対応していますが、`tikzcd`やインライン`\tikz{...}`は未対応です。TikZパッケージによってはファイル参照やshell-escapeを必要とするため、Sandbox内では動かないことがあります。
4. **外部ファイル:** 選択フォルダの外にある画像、`\input`先、読み込み対象へのsymlinkは許可しません。必要なファイルをプロジェクト内へまとめてください。
5. **配布:** 他のMacへの配布には署名・Apple公証が推奨されます。現版は個人利用向けのローカルビルド版です。
6. **GUIの監視モード:** `--watch`機能はCLI版にありますが、このアプリは明示的な「変換」ボタンで実行し、常駐監視はしません。

## 9. より専門的な利用

コマンドラインからの検証は、次のように行えます。

```bash
python3 Resources/converter/convert.py Resources/sample/talk.tex \
  --output /path/to/project/talk.html --project-root /path/to/project
```

`--project-root`では入力・出力・画像・`\input`の参照をこのフォルダに制限します。**サンプルの場所を変えずに実行する場合、rootも入力側のサンプルフォルダに合わせてください。**

本ソフトは公開前のプロトタイプです。GitHubなどへの公開やApple Developer IDによる配布を前提とした署名は実施していません。


## /usr/bin/python3 による xcrun エラーを避ける（修正版）

`xcrun: error: cannot be used within an App Sandbox.` が出た場合、旧版アプリがApple付属の `/usr/bin/python3` を利用した可能性があります。修正版はこれを選択しません。独立したPythonが見つからない場合は、インストール方法をアプリ内で案内します。

Python公式サイト https://www.python.org/downloads/macos/ のmacOS用インストーラを利用し、ターミナルで確認します。

```sh
/Library/Frameworks/Python.framework/Versions/Current/bin/python3 --version
```

これが成功した場合、旧版アプリでも再起動後にそのPythonを優先して使うため、通常は再ビルド不要です。修正版ソースへの更新を希望する場合は、このフォルダで `bash make-app.command` を実行してください。

**注意:** 修正版のSwiftUIアプリについても、実機macOSのSandbox内動作はこの環境では未検証です。外部TeXツールの実行には別の制限が残る可能性があります。Sandbox権限を増やすことは推奨しません。

---

## 表示設定：本文の幅（右端位置）

「文字サイズ・本文幅」→ **「本文の右端位置」** のスライダーを操作すると、本文の右端を画面幅の **45〜100%** に調整できます。左余白は従来のままです。初期値は78%です。

- たとえば70%なら本文の右端がおよそ画面幅の70%に、95%なら右端近くまで広がります。
- 定義・定理・pinbox・証明・通常段落についても、従来の固定`74ch`制限を除去しました。
- 右端を広げすぎると右側の固定目次と重なることがあります。その場合は目次を非表示にするか、スライダーを左へ戻してください。
- **「本文の幅を初期化」** ボタンで78%に戻せます。設定はブラウザが許可する場合、以前の文字サイズ・配色と同様に保存されます。
- 既存のHTMLファイルには反映されません。修正版アプリを`bash make-app.command`でビルドし、原稿を再変換してください。
- 更新によってSandboxの権限は増えません。

---

## TikZ描画で `pxjahyper` がエラーになる場合（2026-11-20修正）

元の原稿が (u)pLaTeX + `dvipdfmx` 用に作られていて、プリアンブルに
`\usepackage{pxjahyper}` を含む場合、TikZ描画用に一時生成した
`standalone` 原稿を LuaLaTeX でコンパイルすると、次のエラーが発生します。

```text
! LaTeX Error: This file needs format `pLaTeX2e'
               but this is `LaTeX2e'.
```

この更新版は、**TikZ用の一時原稿だけ**から `pxjahyper` の読み込みを
除外します（`\usepackage`、`\RequirePackage`、`\PassOptionsToPackage`）。
複数のパッケージをまとめて指定した場合も、他のパッケージの読み込みは残します。
従来どおり `dvipdfmx` などのPDFモードと非互換のdriverオプションも除外します。
元の `.tex` には一切変更を加えません。

`pxjahyper` は (u)pLaTeX + `hyperref` + `dvipdfmx` 用のパッケージであり、
LuaLaTeXでの描画には必要ありません。この互換処理は **TikZの一時プリアンブル限定**です。
他のpLaTeX専用パッケージやマクロについては対応未確認であり、エラーログに応じた個別の対応が必要です。

### Macでの更新手順

1. 現在のアプリを終了する。
2. このソース一式を展開し、`make-app.command`のあるディレクトリに移動する。
3. `bash make-app.command`を実行する。
4. `open -n -a "$PWD/dist/InfiniteBlackboard.app"`で新しいアプリを起動する。
5. 「TeX Liveフォルダを選択」から `/usr/local/texlive/2026` を選択する（必要な場合）。
6. 元の原稿を再変換する。

成功時は変換ログに次の行が表示されます。

```text
TikZ: 一時描画用プリアンブルからLuaLaTeX非対応のpxjahyper指定を1 件除外しました（元の.texは変更しません）。
```

**権限は追加していません。** App Sandboxを解除せず、Full Disk Accessも不要です。
Python変換器の自動テスト16件は通過しています。macOSの実機Sandboxでの
最終動作は、利用者のMacで確認する必要があります。

### 追加対応：MathML数式環境・ローカル`.sty`

最新版では`equation*`と`align*`を独立した数式ブロックとして出力します。原稿と同じフォルダの`.sty`内の単純な`\newcommand`・`\DeclareMathOperator`なども数式に取り込めます。ただしPandocは一般のTeXパッケージを実行しないため、任意のパッケージの全機能を反映できるわけではありません。`Resources/sample/math_and_packages.tex`をサンプルにしてください。

### 2026-11-20 更新メモ

## 追加修正：TikZの数学演算子と図の可読性

- 論文中の `\DeclareMathOperator{\Im}{\mathrm{Im}}` は、元の原稿を編集せず、TikZ画像生成用の一時プリアンブルだけで既存の `\Im` の衝突を回避します。`\renewcommand{\thethmAref}{A}` のように、元クラスに存在しても `standalone` では存在しない命令も、一時文書の中で `\newcommand` にフォールバックします。
- TikZ画像はMac版では、CoreGraphicsベースの `blackboard-pdf-render` helperで既定220DPI（設定により変更可能）のPNGとして画像化します。MacでPopplerの`pdftocairo`が検出される場合はそちらが優先されます。両方使えない場合の `sips` は低解像度になる可能性があるため、更新版のhelperを推奨します。
- HTMLの「図の大きさ」では100%のときに画面幅内へ収め、100%より大きいときには図の縮小上限を解除し、横スクロールで詳細を確認できます。縦長の図に適用されていた画面高の制限を解除しました。
- 完全なLaTeX実行環境の再現ではなく、TikZ描画用に必要なプリアンブル宣言を選択して引き継ぎます。独自クラス・複雑な条件分岐・特殊マクロは引き続き個別調整が必要な場合があります。



## 定理環境の番号継承（2026-11-21追加）

HTMLの定理番号は `\newtheorem{theorem}{Theorem}[section]` と `\newtheorem{prop}[theorem]{Proposition}` で指定したsection付き番号と共有counterに対応します。`\numberwithin`、`\counterwithin`、Appendix、および同じ原稿フォルダにある単純な `.sty` の宣言を読み取ります。既存の `.aux` が新しい場合はその番号を優先します。詳細は同梱の `RELEASE_NOTES_TheoremCounters_20261121.md` を参照してください。
