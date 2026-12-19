# 2026-11-21: LaTeX theorem counters / section numbering

This release extends `RefInheritance_20261121` without changing the user's
LaTeX sources or the image rendering pipeline.

## Implemented

- Read the following `amsthm` declarations from the active preamble (or from
  a simple local `.sty` loaded by `\usepackage`):

  ```latex
  \newtheorem{theorem}{Theorem}[section]
  \newtheorem{proposition}[theorem]{Proposition}
  \newtheorem{lemma}[theorem]{Lemma}
  \newtheorem*{remark}{Remark}
  ```

  HTML headings now share the `theorem` counter and reset it per section:
  `Theorem 1.1`, `Proposition 1.2`, `Lemma 1.3`, and after the next section,
  `Proposition 2.1`. Starred theorem environments remain unnumbered.
- Support `\newtheorem{foo}{Foo}[subsection]`,
  `\numberwithin{theorem}{section}`, `\counterwithin{theorem}{section}`,
  and reset-only `\counterwithin*{theorem}{section}`. `\counterwithout` is
  recognized as a direct relation removal.
- Section numbering after `\appendix` yields `Theorem A.1`, `A.2`, `B.1`.
- Labelled `equation`, `align`, `gather`, etc. can inherit the same section
  resets through `\numberwithin{equation}{section}` or `\counterwithin`;
  `\eqref` and displayed equation number are kept in sync.
- Plain `\ref`, `\cref`, `\Cref`, `\autoref`, and `\eqref` use the new
  theorem/section/equation numbers, even without an `.aux` file. If a fresh
  `.aux` is available, it remains authoritative for labelled targets and
  also updates the visible theorem and equation headings.
- The theorem's optional title and content are preserved when rewriting the
  number; an unlabelled theorem still increments the shared counter.
- Declaration examples in `comment` environments and `%` comments are ignored.

## Verification

Run the focused tests:

```bash
cd Mac/InfiniteBlackboardMac
python3 -m unittest discover -s tests -p 'test_*inheritance.py' -v
```

The tests cover direct counter sharing, section/subsection resets, appendices,
starred environments, local `.sty`, an existing fresh `.aux`, and HTML links.
The bundled `Demo/how_to_use` and `Demo/linear_algebra_lecture` are the only
public demo manuscripts. Their output HTML is regenerated for this release.

## Limits

This remains a static LaTeX reader, not an implementation of TeX execution.
Complex `\renewcommand{\thetheorem}{...}` formats, counters manipulated inside
custom macros, conditional definitions, custom document class section levels,
and nonstandard multi-counter calculations are not guaranteed without a fresh
LaTeX-generated `.aux`. For exact labelled references, compile LaTeX first
and then run the converter against the same source. The input `.tex` is never
rewritten. An old `.aux` is rejected by the converter.

The macOS SwiftUI build/GUI cannot be executed in this Linux environment;
rebuild with `bash make-app.command` on macOS. Python/Pandoc tests validate
the shared conversion code, not App Sandbox behaviour.
