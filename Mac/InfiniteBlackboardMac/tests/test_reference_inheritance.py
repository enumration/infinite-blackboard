"""Reference name and section-number regressions, no graphics or network."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
CONVERT = ROOT / 'Resources/converter/convert.py'
VENDOR = ROOT / 'Resources/converter/vendor'

spec = importlib.util.spec_from_file_location('ib_refs', CONVERT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class ReferenceInheritanceTests(unittest.TestCase):
    SAMPLE = r'''\documentclass{article}
\usepackage{amsthm,amsmath}
\newtheorem{prop}{Proposition}[section]
\crefname{prop}{Proposition}{Propositions}
\Crefname{prop}{PROPOSITION}{PROPOSITIONS}
\crefname{section}{Section}{Sections}
\begin{comment}
\newtheorem{prop}{命題}
\end{comment}
\begin{document}
\section{Main ideas}\label{sec:main}
\subsection{A useful detail}\label{sec:detail}
\begin{prop}\label{prop:main}A useful statement.\end{prop}
See \cref{prop:main}, \Cref{prop:main}, \ref{sec:detail}, \cref{sec:detail}.
\appendix
\section{A supplement}\label{app:sup}
See \ref{app:sup}.
\end{document}
'''

    def test_dormant_theorem_declaration_does_not_override_author_name(self):
        self.assertEqual(module.discover_theorem_environments(self.SAMPLE)['prop'][1], 'Proposition')
        self.assertEqual(module.discover_reference_name_overrides(self.SAMPLE)[('Crefname','prop')], 'PROPOSITION')
        self.assertNotIn('命題', module.strip_latex_comment_environments(self.SAMPLE))

    def test_section_references_and_tooltips(self):
        source, refs = module.tokenize_crossrefs(self.SAMPLE)
        soup = BeautifulSoup('''<section class="level1" id="sec:main"><h1>Main ideas</h1>
          <section class="level2" id="sec:detail"><h2>A useful detail</h2>
          <div id="prop:main" class="prop"><p><strong>Proposition 1</strong>. Text</p></div>
          <p>'''+source.split(r'\begin{document}')[1].split(r'\appendix')[0].split(r'\begin{prop}')[1].split(r'\end{prop}')[1].split(r'\subsection')[0]+'''</p></section></section>
          <section class="level1 blackboard-appendix" id="app:sup" data-blackboard-section-number="A"><h1>Appendix A supplement</h1></section>''','html.parser')
        module.decorate_custom_theorems(soup,module.discover_theorem_environments(self.SAMPLE))
        module.annotate_section_references(soup)
        self.assertEqual(soup.select_one('#sec\\:detail')['data-blackboard-section-number'],'1.1')
        self.assertEqual(soup.select_one('#app\\:sup')['data-blackboard-section-number'],'A')

    @unittest.skipUnless(__import__('shutil').which('pandoc'), 'pandoc missing')
    def test_integrated_html_preserves_names_and_references(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            tex=root/'sample.tex'; html=root/'sample.html'
            tex.write_text(self.SAMPLE,encoding='utf-8')
            result=subprocess.run([sys.executable, str(CONVERT), str(tex), str(html)],
                                  env={**os.environ, 'PYTHONPATH':str(VENDOR)},
                                  capture_output=True,text=True,timeout=90)
            self.assertEqual(result.returncode,0,result.stderr)
            soup=BeautifulSoup(html.read_text(encoding='utf-8'),'html.parser')
            values=[x.get_text(' ',strip=True) for x in soup.select('a.crossref-link')]
            self.assertIn('Proposition 1.1',values)
            self.assertIn('PROPOSITION 1.1',values)
            self.assertIn('1.1',values)
            self.assertIn('Section 1.1',values)
            self.assertIn('A',values)
            target=next(x for x in soup.select('a.crossref-link') if x.text=='1.1')
            self.assertIn('A useful detail',target['title'])
            self.assertIn('Proposition',soup.select_one('.blackboard-theorem strong').text)
            self.assertNotIn('命題',soup.select_one('.blackboard-theorem strong').text)

    def test_fresh_aux_replaces_inferred_numbers(self):
        with tempfile.TemporaryDirectory() as td:
            tex=Path(td)/'example.tex';tex.write_text('initial',encoding='utf-8')
            aux=tex.with_suffix('.aux')
            aux.write_text(r'\newlabel{prop:main}{{2.3}{5}{Proof}{prop.2.3}{}}'+'\n',encoding='utf-8')
            self.assertEqual(module.read_recent_latex_aux(tex)['prop:main'],'2.3')
            soup=BeautifulSoup('<div id="prop:main" class="blackboard-theorem" data-theorem-heading="Proposition"><p><strong>Proposition 1</strong>. Proof.</p></div>','html.parser')
            self.assertEqual(module.apply_latex_aux_numbers(soup,{'prop:main':'2.3'}),1)
            self.assertIn('Proposition 2.3',soup.get_text())

if __name__=='__main__':
    unittest.main()
