# Infinite Blackboard

**LaTeXで書いた講演資料を、ブラウザで発表できる縦スクロール型のスライドに。**

数学の講演では、定理と証明を別々のスライドに切るより、話の流れに沿って同じ画面を送りながら説明したいことがあります。Infinite Blackboard はそのための LaTeX → HTML 変換器です。数式や図を含む原稿を、ブラウザで開ける1枚のHTMLに変換します。

- **発表する**：縦にスクロールしながら、展開に合わせて証明や補足を開けます。文字や図の大きさもブラウザ上で調整できます。
- **配布する**：発表に使ったHTMLをそのまま共有できます。印刷や書き込み用には、同じLaTeX原稿から作ったPDFも一緒に配布できます。

## まず試す

Python 3.9以上とPandocを用意し、リポジトリのルートで実行します。

```sh
python3 Manual/tools/convert.py Manual/demo/how_to_use/talk.tex -o talk.html
```

生成された `talk.html` をブラウザで開きます。TikZの図を変換する場合など、追加で必要なツールは [詳しい使い方](Manual/README.md) を参照してください。

## サンプル

- [使い方ガイド](Manual/demo/how_to_use/)
- [線形代数の講演資料](Manual/demo/linear_algebra_lecture/)

各フォルダに `.tex`、変換済みの `.html`、比較用の `.pdf` が入っています。変換済みHTMLをダウンロードすれば、変換器を入れる前に表示を試せます。
