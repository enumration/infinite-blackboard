"""Counter sharing/section reset/appendix integration for Infinite Blackboard."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CONVERT = ROOT / 'Resources/converter/convert.py'
VENDOR = ROOT / 'Resources/converter/vendor'
spec = importlib.util.spec_from_file_location('ib_counter_test', CONVERT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
from bs4 import BeautifulSoup


class TheoremCounterInheritanceTests(unittest.TestCase):
    SOURCE = r'''\documentclass{article}
\usepackage{amsmath,amsthm}
\newtheorem{theorem}{Theorem}[section]
\newtheorem{prop}[theorem]{Proposition}
\newtheorem{lemma}[theorem]{Lemma}
\newtheorem*{remark}{Remark}
\numberwithin{equation}{section}
\begin{document}
\section{First}\label{sec:first}
\begin{theorem}\label{thm:first}First.\end{theorem}
\begin{prop}[Optional title]\label{prop:second}Second.\end{prop}
\begin{lemma}\label{lemma:third}Third.\end{lemma}
\begin{equation}a=b\label{eq:first}\end{equation}
See \ref{thm:first}, \cref{prop:second}, \eqref{eq:first}.
\section{Second}
\begin{prop}\label{prop:fourth}Fourth.\end{prop}
\begin{theorem}Unlabelled.\end{theorem}
\begin{remark}\label{remark:star}A remark.\end{remark}
\appendix
\section{Supplement}\label{sec:supp}
\begin{theorem}\label{thm:appendix}Appendix statement.\end{theorem}
\begin{equation}x=y\label{eq:appendix}\end{equation}
See \ref{sec:supp}, \cref{thm:appendix}, \eqref{eq:appendix}.
\end{document}
'''

    def run_convert(self, source, extra=None):
        with tempfile.TemporaryDirectory() as td:
            tex = Path(td) / 'sample.tex'
            html = Path(td) / 'sample.html'
            tex.write_text(source, encoding='utf-8')
            if extra:
                extra(tex)
            run = subprocess.run(
                [sys.executable, '-S', str(CONVERT), str(tex), str(html), '--lang', 'en'],
                capture_output=True, text=True,
                env={**os.environ, 'PYTHONPATH': str(VENDOR)}, timeout=90)
            self.assertEqual(run.returncode, 0, run.stderr)
            return BeautifulSoup(html.read_text(encoding='utf-8'), 'html.parser')

    def test_shared_counter_and_starred_declarations(self):
        specs = module.discover_theorem_counters(self.SOURCE)
        for env in ('theorem', 'prop', 'lemma'):
            self.assertEqual(specs[env]['root'], 'theorem')
            self.assertEqual(specs[env]['within'], 'section')
            self.assertTrue(specs[env]['prefix'])
        self.assertTrue(specs['remark']['starred'])
        self.assertEqual(module.collect_equation_numbers(self.SOURCE),
                         {'eq:first': '1.1', 'eq:appendix': 'A.1'})

    @unittest.skipUnless(shutil.which('pandoc'), 'pandoc missing')
    def test_html_theorems_refs_and_appendix_without_aux(self):
        soup = self.run_convert(self.SOURCE)
        expected = {
            'thm:first': 'Theorem 1.1',
            'prop:second': 'Proposition 1.2',
            'lemma:third': 'Lemma 1.3',
            'prop:fourth': 'Proposition 2.1',
            'thm:appendix': 'Theorem A.1',
        }
        for label, heading in expected.items():
            element = soup.find(id=label)
            self.assertEqual(element.find('strong').get_text(' ', strip=True), heading)
            self.assertEqual(element['data-blackboard-theorem-number'], heading.split(' ')[-1])
        self.assertIn('Theorem 2.2', [x.find('strong').get_text(' ',strip=True)
                                    for x in soup.select('.blackboard-theorem')])
        star = soup.find(id='remark:star')
        self.assertEqual(star.get('data-blackboard-theorem-starred'), 'true')
        self.assertEqual(star.find('strong').get_text(' ', strip=True), 'Remark')
        self.assertIn('Optional title', soup.find(id='prop:second').get_text(' ',strip=True))
        refs = [(a['data-ref-label'], a.get_text(' ',strip=True))
                for a in soup.select('a.crossref-link')]
        for pair in [('thm:first','1.1'),('prop:second','Proposition 1.2'),
                     ('eq:first','(1.1)'),('sec:supp','A'),
                     ('thm:appendix','Theorem A.1'),('eq:appendix','(A.1)')]:
            self.assertIn(pair, refs)
        self.assertEqual(soup.find(id='eq:appendix')['data-blackboard-equation-number'],'A.1')
        self.assertIn('(A.1)', soup.find(id='eq:appendix').parent.get_text(' ',strip=True))

    def test_numberwithin_counterwithin_and_reset_only(self):
        source = r'''\documentclass{article}
\usepackage{amsthm,amsmath}
\newtheorem{alpha}{Alpha}
\newtheorem{beta}{Beta}
\numberwithin{alpha}{subsection}
\counterwithin*{beta}{section}
\counterwithin{equation}{section}
\begin{document}
\section{First}
\subsection{One}
\begin{alpha}\label{a1}Test.\end{alpha}
\begin{beta}\label{b1}Test.\end{beta}
\begin{equation}x=1\label{e1}\end{equation}
\subsection{Two}
\begin{alpha}\label{a2}Test.\end{alpha}
\begin{beta}\label{b2}Test.\end{beta}
\section{Second}
\begin{alpha}\label{a3}Test.\end{alpha}
\begin{beta}\label{b3}Test.\end{beta}
\begin{equation}x=2\label{e2}\end{equation}
\end{document}'''
        specs = module.discover_theorem_counters(source)
        self.assertEqual((specs['alpha']['within'],specs['alpha']['prefix']), ('subsection',True))
        self.assertEqual((specs['beta']['within'],specs['beta']['prefix']), ('section',False))
        self.assertEqual(module.collect_equation_numbers(source),{'e1':'1.1','e2':'2.1'})
        if shutil.which('pandoc'):
            soup = self.run_convert(source)
            self.assertEqual([(key, soup.find(id=key)['data-blackboard-theorem-number'])
                              for key in ('a1','a2','a3','b1','b2','b3')],
                             [('a1','1.1.1'),('a2','1.2.1'),('a3','2.0.1'),
                              ('b1','1'),('b2','2'),('b3','1')])

    def test_comment_and_dormant_declarations_ignored(self):
        source = self.SOURCE.replace(r'\begin{document}',
                                     r'''% \newtheorem{prop}{Wrong}[section]
\begin{comment}
\newtheorem{theorem}{Wrong}
\counterwithin{theorem}{subsubsection}
\end{comment}
\begin{document}''')
        specs=module.discover_theorem_counters(source)
        self.assertEqual(specs['prop']['root'],'theorem')
        self.assertEqual(specs['prop']['within'],'section')

    @unittest.skipUnless(shutil.which('pandoc'), 'pandoc missing')
    def test_fresh_aux_overrides_theorem_and_equation(self):
        def aux(tex):
            # Existing auxiliary output is newer than the source, and it is
            # authoritative for custom \thetheorem/\theequation formatting.
            tex.with_suffix('.aux').write_text(
                '\\newlabel{prop:second}{{VII-9}{3}{title}{prop.9}{}}\n'
                '\\newlabel{eq:first}{{VII-7}{3}{title}{equation.7}{}}\n',
                encoding='utf-8')
            os.utime(tex.with_suffix('.aux'), (tex.stat().st_mtime + 5,
                                               tex.stat().st_mtime + 5))
        soup=self.run_convert(self.SOURCE, aux)
        self.assertEqual(soup.find(id='prop:second').find('strong').get_text(' ',strip=True),
                         'Proposition VII-9')
        self.assertEqual(soup.find(id='eq:first')['data-blackboard-equation-number'], 'VII-7')
        self.assertIn('(VII-7)', soup.find(id='eq:first').parent.get_text(' ',strip=True))
        self.assertIn(('prop:second','Proposition VII-9'),
                      [(a['data-ref-label'], a.get_text(' ',strip=True))
                       for a in soup.select('a.crossref-link')])


    @unittest.skipUnless(shutil.which('pandoc'), 'pandoc missing')
    def test_local_sty_declarations_are_used_without_modifying_source(self):
        source = r'''\documentclass{article}
\usepackage{mythms}
\begin{document}
\section{One}
\begin{theorem}\label{t:first}Statement.\end{theorem}
\begin{prop}\label{p:second}Another.\end{prop}
\section{Two}
\begin{prop}\label{p:third}Last.\end{prop}
See \cref{p:third}.
\end{document}'''
        with tempfile.TemporaryDirectory() as td:
            tex = Path(td)/'sample.tex'; out = tex.with_suffix('.html')
            tex.write_text(source, encoding='utf-8')
            (Path(td)/'mythms.sty').write_text(r'''\ProvidesPackage{mythms}
\RequirePackage{amsthm}
\newtheorem{theorem}{Theorem}[section]
\newtheorem{prop}[theorem]{Proposition}''', encoding='utf-8')
            result = subprocess.run([sys.executable, '-S', str(CONVERT), str(tex), str(out)],
                                    capture_output=True,text=True,
                                    env={**os.environ,'PYTHONPATH':str(VENDOR)}, timeout=90)
            self.assertEqual(result.returncode,0,result.stderr)
            soup=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            self.assertEqual([soup.find(id=i)['data-blackboard-theorem-number']
                              for i in ('t:first','p:second','p:third')], ['1.1','1.2','2.1'])
            self.assertIn('Proposition 2.1',
                          [a.get_text(' ',strip=True) for a in soup.select('a.crossref-link')])
            self.assertEqual(tex.read_text(encoding='utf-8'),source)


if __name__ == '__main__':
    unittest.main()
