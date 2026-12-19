# Infinite Blackboard

**LaTeXで書いた講演資料を、ブラウザで発表できる縦スクロール型のスライドに。**

数学の講演では、定理と証明を何枚ものスライドに分けず、議論の流れに沿って見せたいことがあります。Infinite Blackboard はそのための LaTeX → HTML 変換器です。数式や図を含む原稿を、ブラウザで開ける1枚のHTMLに変換します。

## ブラウザで試す

- [使い方デモを見る](https://enumration.github.io/infinite-blackboard/)
- [線形代数の講演を見る](https://enumration.github.io/infinite-blackboard/linear-algebra.html)

インストールやダウンロードなしで、発表画面を試せます。

## 発表する・配布する

- **発表はHTMLで。** 縦にスクロールしながら、必要なときだけ証明や補足を開けます。文字や図の大きさもブラウザで調整できます。
- **配布はHTMLでもPDFでも。** 発表に使ったHTMLは、受け取った人もオフラインで開けます。印刷や書き込み用には、同じLaTeX原稿から作ったPDFも一緒に配布できます。

## 自分の原稿を変換する

Python 3.9以上とPandocを用意し、リポジトリのルートで次を実行します。

```sh
python3 Manual/tools/convert.py Manual/demo/how_to_use/talk.tex -o talk.html
```

生成された `talk.html` をブラウザで開きます。TikZの図を変換する場合など、追加で必要なツールは [詳しい使い方](Manual/README.md) を参照してください。

## macOSアプリ版（ソース）

Macでは、原稿フォルダを選んで変換できるアプリ版も用意しています。現在はビルド済みアプリではなく、ソースを配布しています。

Xcode Command Line Tools、Python 3、Pandocを用意し、リポジトリのルートから実行します。

```sh
cd Mac/InfiniteBlackboardMac
bash make-app.command
```

ビルドに成功すると `dist/InfiniteBlackboard.app` が生成されます。詳しくは [macOS版の説明](Mac/InfiniteBlackboardMac/README_CURRENT.md) を参照してください。

## サンプルファイル

- [使い方ガイド](Manual/demo/how_to_use/)
- [線形代数の講演資料](Manual/demo/linear_algebra_lecture/)

各フォルダに、LaTeX原稿（`.tex`）、オフラインで読めるHTML版（`.html`）、印刷・配布用のPDF版（`.pdf`）が入っています。変換済みのHTMLは、ダウンロードしてブラウザで開くだけで試せます。

LaTeX原稿からHTMLを作り直す場合は、Python 3.9以上、Pandoc、TikZとLuaLaTeXが使えるTeX Live（MacではMacTeX）、Poppler（`pdftocairo`）が必要です。

## 開発について

Infinite Blackboard のコードとサンプルファイルは、ChatGPTを使って作成しました。

## ライセンス

Infinite Blackboard 独自のコードは [MIT License](LICENSE) で公開しています。個人・商用を問わず、自由に利用・改変・再配布できます。改変版を配布する場合も、ソースコードを公開する必要はありません。

コードの全部または実質的な部分を配布する場合は、著作権表示とライセンス文を残してください。同梱ライブラリにはそれぞれのライセンスが適用されます。詳しくは [第三者ライセンス](Manual/ThirdPartyNotices/) を参照してください。
