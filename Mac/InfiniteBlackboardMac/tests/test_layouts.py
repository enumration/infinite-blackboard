"""Horizontal LaTeX boxes, nested layouts, captions and cross-references."""
import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CONVERT = ROOT / 'Resources/converter/convert.py'
spec = importlib.util.spec_from_file_location('ib_layout_tests', CONVERT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
from bs4 import BeautifulSoup

PREAMBLE = r'''\documentclass{article}
\usepackage{amsmath,amsthm,subcaption}
\newtheorem{theorem}{Theorem}[section]
\begin{document}
\section{Test}
'''


@unittest.skipUnless(shutil.which('pandoc'), 'pandoc missing')
class LayoutTests(unittest.TestCase):
    def convert(self, text, aux=None):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'test.tex'; out=path.with_suffix('.html')
            path.write_text(PREAMBLE+text+r'\end{document}',encoding='utf-8')
            if aux:
                path.with_suffix('.aux').write_text(aux,encoding='utf-8')
            module.convert(path,out,CONVERT.parent/'style.css',CONVERT.parent/'controls.js',lang='en')
            soup=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            self.assertNotIn('BLACKBOARDLAYOUT',soup.select_one('#board').get_text())
            return soup

    def test_minipage_parbox_nested_and_glue(self):
        soup=self.convert(r'''
\begin{minipage}[t]{.52\textwidth}
Left $x$.
\begin{theorem}\label{thm:x}Statement.\end{theorem}
\begin{equation}x=1\label{eq:x}\end{equation}
\end{minipage}% no intervening space
\hfill
\begin{minipage}[b]{.42\linewidth}
\centering
\parbox{.4\linewidth}{Nested A}\hspace{1em}\parbox{.4\linewidth}{Nested B $y$}
\end{minipage}

\parbox{2cm}{Separate paragraph.}
See \ref{thm:x}, \eqref{eq:x}.
''')
        row=soup.select_one('.blackboard-layout-row')
        cells=row.select(':scope > .blackboard-layout-cell')
        self.assertEqual(len(cells),2)
        self.assertIn('52%',cells[0]['style']); self.assertIn('flex-start',cells[0]['style'])
        self.assertIn('42%',cells[1]['style']); self.assertIn('flex-end',cells[1]['style'])
        self.assertEqual(len(cells[1].select('.blackboard-parbox')),2)
        self.assertIn('1em',cells[1].select_one('.blackboard-layout-fixed')['style'])
        self.assertEqual(len(row.select(':scope > .blackboard-layout-fill')),1)
        self.assertEqual(soup.find(id='thm:x')['data-blackboard-theorem-number'],'1.1')
        self.assertEqual([a.text for a in soup.select('.crossref-link')],['1.1','(1)'])
        self.assertIn('2cm',soup.select('.blackboard-parbox')[-1]['style'])

    def test_subfigure_subtable_references_without_aux(self):
        soup=self.convert(r'''
\begin{figure}\caption{Ordinary first}\label{fig:ordinary}\end{figure}
\begin{figure}\centering
\begin{subfigure}{.45\linewidth}A\caption{First $x$}\label{fig:a}\end{subfigure}\hfill
\begin{subfigure}{.45\linewidth}B\caption[Short]{Second}\label{fig:b}\end{subfigure}
\caption{Parent}\label{fig:p}\end{figure}
\begin{table}\centering
\begin{subtable}{.45\linewidth}\begin{tabular}{|c|}\hline A\\\hline\end{tabular}\caption{First}\label{tab:a}\end{subtable}\hfill
\begin{subtable}{.45\linewidth}\begin{tabular}{c}B\end{tabular}\caption{Second}\label{tab:b}\end{subtable}
\caption{Parent table}\label{tab:p}\end{table}
See \ref{fig:a}, \subref{fig:b}, \cref{fig:p}, \ref{tab:a}, \cref{tab:p}.
''')
        self.assertEqual([a.text for a in soup.select('.crossref-link')],['2a','b','Figure 2','1a','Table 1'])
        self.assertEqual(soup.find(id='fig:a').select_one('figcaption span').text,'(a) ')
        self.assertIsNotNone(soup.find(id='fig:a').select_one('math'))
        self.assertEqual(len(soup.find(id='tab:p').select('table')),2)
        self.assertIsNotNone(soup.find(id='tab:a').select_one('.blackboard-ruled-table'))

    def test_aux_overrides_subfigure_numbers(self):
        soup=self.convert(r'''
\begin{figure}\begin{subfigure}{.4\linewidth}A\caption{Sub}\label{fig:a}\end{subfigure}
\caption{Parent}\label{fig:p}\end{figure}
See \ref{fig:a}, \subref{fig:a}, \ref{fig:p}.
''',r'''\newlabel{fig:a}{{7c}{1}{}{subfigure.7.3}{}}
\newlabel{sub@fig:a}{{c}{1}{}{subfigure.7.3}{}}
\newlabel{fig:p}{{7}{1}{}{figure.7}{}}
''')
        self.assertEqual([a.text for a in soup.select('.crossref-link')],['7c','c','7'])
        self.assertEqual(soup.find(id='fig:a').select_one('figcaption span').text,'(c) ')
        self.assertEqual(soup.find(id='fig:p').select_one(':scope > figcaption span').text,'Figure 7: ')

    def test_minipages_with_separate_captions(self):
        soup=self.convert(r'''
\begin{figure}
\begin{minipage}{.45\linewidth}A\caption{First}\label{fig:a}\end{minipage}\hfill
\begin{minipage}{.45\linewidth}B\caption{Second}\label{fig:b}\end{minipage}
\end{figure}
\begin{minipage}{.5\linewidth}C\captionof{figure}{Third}\label{fig:c}\end{minipage}
See \ref{fig:a}, \ref{fig:b}, \ref{fig:c}.
''')
        self.assertEqual([a.text for a in soup.select('.crossref-link')],['1','2','3'])
        self.assertEqual(soup.find(id='fig:b').select_one('.blackboard-layout-caption-number').text,'Figure 2: ')

    def test_verbatim_and_comments_are_not_layouts(self):
        soup=self.convert(r'''
% \begin{minipage}{.3\linewidth} dormant \end{minipage}
\verb|\begin{minipage}{.3\linewidth}|
\begin{verbatim}
\parbox{2cm}{Example}
\end{verbatim}
''')
        self.assertFalse(soup.select('.blackboard-layout-cell'))
        self.assertIn(r'\parbox{2cm}{Example}',soup.select_one('#board').get_text())

if __name__=='__main__': unittest.main()
