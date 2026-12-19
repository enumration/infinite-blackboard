"""この環境で実施できる、アプリ同梱変換器の最低限の回帰テスト。"""
import os
import json
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONVERTER = ROOT / 'Resources' / 'converter' / 'convert.py'
SAMPLE = ROOT / 'Resources' / 'sample'
VENDOR = ROOT / 'Resources' / 'converter' / 'vendor'

# Short, self-contained regression fixture. The distributed demo itself only
# contains how_to_use and linear_algebra_lecture.
TEST_BASIC_TEX = r"""\documentclass{article}
\usepackage{amsmath,amsthm,tikz}
\newtheorem{definition}{Definition}
\begin{document}
\section{Sample}
\begin{definition}\label{def:test}Let $x\in E$ be a point.\end{definition}
\begin{proof}A short proof using $x=x$.\end{proof}
\begin{tikzpicture}\draw[->] (0,0)--(2,1);\end{tikzpicture}
\begin{tikzpicture}\node[draw] at (0,0) {$x+y$};\end{tikzpicture}
\end{document}
"""

def prepare_basic_project(directory):
    directory.mkdir(parents=True,exist_ok=True)
    (directory/'talk.tex').write_text(TEST_BASIC_TEX,encoding='utf-8')

class Tests(unittest.TestCase):
    def run_converter(self, arguments):
        env = dict(os.environ)
        env.update(PYTHONPATH=str(VENDOR), PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1')
        return subprocess.run(
            [sys.executable, '-S', str(CONVERTER), *map(str, arguments)],
            capture_output=True, text=True, encoding='utf-8', env=env, timeout=120)

    def test_dvisvgm_is_a_supported_optional_svg_converter(self):
        import importlib.util
        from unittest.mock import patch
        from subprocess import CompletedProcess
        spec = importlib.util.spec_from_file_location('ib_optional_dvisvgm', str(CONVERTER))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        def available(name, env_var=''):
            if name == 'dvisvgm':return '/mock/dvisvgm'
            return None
        with patch.object(module, 'find_external_tool', side_effect=available), \
             patch.object(module.subprocess, 'run', return_value=CompletedProcess([], 0, 'version', '')):
            self.assertEqual(module.choose_image_export('svg'),('dvisvgm','/mock/dvisvgm'))

    def test_svg_missing_converter_falls_back_to_png(self):
        import importlib.util
        from unittest.mock import patch
        spec = importlib.util.spec_from_file_location('ib_svg_fallback', str(CONVERTER))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        def renderer(fmt):
            if fmt == 'svg':
                raise RuntimeError('SVG unavailable')
            if fmt == 'png':
                return ('quartz', '/mock/native-renderer')
            raise AssertionError(fmt)
        with patch.object(module, 'choose_image_export', side_effect=renderer):
            self.assertEqual(module.resolve_image_format('svg'), 'png')
            self.assertEqual(module.resolve_image_format('png'), 'png')

    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pdftocairo') and shutil.which('pandoc'),
                         'Poppler SVG test requires LaTeX, Pandoc, pdftocairo')
    def test_svg_with_poppler_without_pdf2svg_or_inkscape(self):
        from unittest.mock import patch
        import importlib.util
        spec = importlib.util.spec_from_file_location('ib_svg_poppler', str(CONVERTER))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        real_find = module.find_external_tool
        def available_only_poppler(name, env_var=None):
            if name in ('pdf2svg', 'inkscape', 'dvisvgm'):
                return None
            return real_find(name, env_var)
        with patch.object(module, 'find_external_tool', side_effect=available_only_poppler):
            self.assertEqual(module.choose_image_export('svg')[0], 'pdftocairo-svg')
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            tex = project/'figure.tex'
            tex.write_text(r'''\documentclass{article}
\usepackage{tikz}
\begin{document}
\begin{tikzpicture}\draw[->] (0,0)--(1,1);\end{tikzpicture}
\end{document}
''', encoding='utf-8')
            html = project/'figure.html'
            result = self.run_converter([tex, '--output', html, '--project-root', project,
                                         '--tikz-format', 'svg'])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('data:image/svg+xml;base64,', html.read_text(encoding='utf-8'))

    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pandoc') and shutil.which('pdftocairo'),
                         'cases* integration needs TeX, Pandoc, Poppler')
    def test_cases_star_inline_and_display_preserve_text_mode_dollars(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            tex = project/'cases.tex'
            original = r'''\documentclass{article}
\usepackage{mathtools}
\begin{document}
Inline $f(x)=\begin{cases*}x & if $x>0$ \\ 0 & otherwise\end{cases*}$.
\begin{equation*}
f(x)=\begin{cases*}x & if $x>0$ \\ 0 & otherwise\end{cases*}
\end{equation*}
\end{document}
'''
            tex.write_text(original, encoding='utf-8')
            html = project/'cases.html'
            result = self.run_converter([tex,'--output',html,'--project-root',project])
            self.assertEqual(result.returncode, 0, result.stderr)
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html.read_text(encoding='utf-8'), 'html.parser')
            self.assertEqual(len(soup.select('math mtable')), 2, result.stdout)
            self.assertEqual(len(soup.select('img.rendered-math-image')), 0)
            self.assertEqual(len(soup.select('.blackboard-math-fallback')), 0)
            self.assertEqual(tex.read_text(encoding='utf-8'), original)

    def test_bundled_beautifulsoup_is_complete(self):
        self.assertTrue((VENDOR / 'bs4' / '__init__.py').is_file())
        self.assertTrue((VENDOR / 'bs4' / 'builder' / '__init__.py').is_file())
        self.assertTrue((VENDOR / 'soupsieve' / '__init__.py').is_file())
        x = subprocess.run(
            [sys.executable, '-S', '-c',
             'from bs4 import BeautifulSoup; print(BeautifulSoup("<p>OK</p>", "html.parser").p.text)'],
            text=True, capture_output=True,
            env={**os.environ, 'PYTHONPATH': str(VENDOR), 'PYTHONNOUSERSITE': '1'},
            timeout=30,
        )
        self.assertEqual(x.returncode, 0, x.stderr)
        self.assertEqual(x.stdout.strip(), 'OK')

    def test_tikz_preamble_excludes_dvi_drivers_only(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('ib_driver_fix_test', str(CONVERTER))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        original = (r'\usepackage[dvipdfmx,unicode]{hyperref}' + '\n'
                    + r'\PassOptionsToPackage{dvipsnames,dvipdfmx}{xcolor}' + '\n'
                    + r'\RequirePackage[dvipdfmx]{graphicx}' + '\n'
                    + r'\usetikzlibrary{positioning,arrows.meta}' + '\n'
                    + r'\newcommand{\myvec}[1]{\mathbf{#1}}')
        sanitized, count = module.normalize_tikz_pdf_preamble(original, 'lualatex')
        self.assertEqual(count, 3)
        self.assertIn(r'\usepackage[unicode]{hyperref}', sanitized)
        self.assertIn(r'\PassOptionsToPackage{dvipsnames}{xcolor}', sanitized)
        self.assertIn(r'\RequirePackage{graphicx}', sanitized)
        self.assertIn(r'\usetikzlibrary{positioning,arrows.meta}', sanitized)
        self.assertIn(r'\newcommand{\myvec}[1]{\mathbf{#1}}', sanitized)
        self.assertEqual(module.normalize_tikz_pdf_preamble(original, 'xelatex'), (original, 0))

    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pdftocairo') and shutil.which('pandoc'),
                         'TikZ integration needs LaTeX, Poppler and Pandoc')
    def test_tikz_hyperref_dvipdfmx_inherited_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            source = project / 'driver.tex'
            original = (r'''\documentclass{article}
\PassOptionsToPackage{unicode,dvipdfmx}{hyperref}
\usepackage[dvipdfmx]{graphicx}
\usepackage[dvipdfmx]{hyperref}
\usepackage{tikz}
\usetikzlibrary{arrows.meta}
\begin{document}
\section{TikZ diagram}
\begin{tikzpicture}
\node[draw] (a) at (0,0) {$A$};
\node[draw] (b) at (2,0) {$B$};
\draw[-{Stealth}] (a)--(b);
\end{tikzpicture}
\end{document}
''')
            source.write_text(original, encoding='utf-8')
            out = project / 'driver.html'
            result = self.run_converter([source, '--output', out, '--project-root', project,
                                         '--tikz-cache', project / '.blackboard-tikz-cache'])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('driver指定', result.stdout)
            self.assertIn('data:image/png;base64,', out.read_text(encoding='utf-8'))
            self.assertEqual(source.read_text(encoding='utf-8'), original)

    def test_tikz_preamble_omits_pxjahyper_only(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('ib_pxjahyper_test', str(CONVERTER))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        original = (r'\usepackage[unicode,dvipdfmx]{hyperref}' + '\n'
                    + r'\usepackage{tikz,pxjahyper,amsmath}' + '\n'
                    + r'\RequirePackage[unicode]{pxjahyper}' + '\n'
                    + r'\PassOptionsToPackage{unicode}{pxjahyper}' + '\n'
                    + r'\usetikzlibrary{positioning,arrows.meta}')
        normalized, dvi_count = module.normalize_tikz_pdf_preamble(original, 'lualatex')
        sanitized, removed = module.omit_tikz_platex_only_packages(normalized, 'lualatex')
        self.assertEqual(dvi_count, 1)
        self.assertEqual(removed, 3)
        self.assertNotIn('pxjahyper', sanitized)
        self.assertIn(r'\usepackage{tikz,amsmath}', sanitized)
        self.assertIn(r'\usepackage[unicode]{hyperref}', sanitized)
        self.assertIn(r'\usetikzlibrary{positioning,arrows.meta}', sanitized)
        self.assertEqual(module.omit_tikz_platex_only_packages(original, 'xelatex'), (original, 0))

    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pdftocairo') and shutil.which('pandoc'),
                         'TikZ integration needs LaTeX, Poppler and Pandoc')
    def test_tikz_pxjahyper_and_dvipdfmx_inherited_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            source = project / 'ptex-doc.tex'
            original = (r'''\documentclass{article}
\PassOptionsToPackage{dvipdfmx}{hyperref}
\usepackage[unicode,dvipdfmx]{hyperref}
\usepackage{pxjahyper}
\usepackage{tikz,amsmath}
\usetikzlibrary{arrows.meta}
\begin{document}
\section{TikZ diagram}
\begin{tikzpicture}
\node[draw] (a) at (0,0) {$A$};
\node[draw] (b) at (2,0) {$B$};
\draw[-{Stealth}] (a)--(b);
\end{tikzpicture}
\end{document}
''')
            source.write_text(original, encoding='utf-8')
            out = project / 'ptex-doc.html'
            result = self.run_converter([source, '--output', out, '--project-root', project,
                                         '--tikz-cache', project / '.blackboard-tikz-cache'])
            self.assertEqual(result.returncode, 0, result.stderr)
            # A drawing-only preamble can discard pxjahyper earlier while
            # selecting safe packages, so the absence of the log line is fine.
            self.assertIn('driver指定', result.stdout)
            self.assertIn('data:image/png;base64,', out.read_text(encoding='utf-8'))
            self.assertEqual(source.read_text(encoding='utf-8'), original)

    def test_explicit_latex_helper_path(self):
        import importlib.util
        from unittest.mock import patch
        spec = importlib.util.spec_from_file_location('ib_converter_under_test', str(CONVERTER))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch.dict(os.environ, {'BLACKBOARD_LATEX': sys.executable}):
            self.assertEqual(module.find_tex_engine('lualatex'), sys.executable)
        self.assertEqual(module.choose_image_export('png')[0], 'pdftocairo') if shutil.which('pdftocairo') else None

    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pdftocairo') and shutil.which('pandoc'),
                         'tabular PDF fallback needs LaTeX, Poppler and Pandoc')
    def test_tabular_inside_equation_is_rasterized_not_mathjax_error(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td)
            tex = project / 'tabular.tex'
            original = r'''\documentclass{article}
\usepackage{amsmath}
\begin{document}
\begin{equation*}
\begin{tabular}{|c|c|c|c|}\cline{4-4}
\multicolumn{2}{c}{}&\quad&\quad\\ \hline
\quad&\multicolumn{2}{c}{}\\ \cline{1-1}
\quad&\multicolumn{2}{c}{}\\ \cline{1-1}
\end{tabular},\qquad
\begin{aligned}P&=1,\\ Q&=2.\end{aligned}
\end{equation*}
\end{document}
'''
            tex.write_text(original, encoding='utf-8')
            html = project/'tabular.html'
            run = self.run_converter([tex, '-o', html, '--project-root', project])
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn('TeX固有数式の画像化 1 件', run.stdout)
            result = html.read_text(encoding='utf-8')
            self.assertIn('class="tikz-image rendered-math-image tex-only-math-image"', result)
            board_html = result.split('<main id="board">', 1)[1].split('</main>', 1)[0]
            self.assertNotIn('Unknown environment', board_html)
            self.assertEqual(tex.read_text(encoding='utf-8'), original)

    def test_inline_tikz_scales_to_70pt_through_em(self):
        js = (ROOT/'Resources/converter/controls.js').read_text(encoding='utf-8')
        css = (ROOT/'Resources/converter/style.css').read_text(encoding='utf-8')
        self.assertIn('img.style.width=`${Math.round(emWidth*1000)/1000}em`', js)
        self.assertIn('--board-font-size:20pt', css)
        self.assertIn('--board-font-size', js)
        self.assertIn('600', CONVERTER.read_text(encoding='utf-8'))

    def test_build_script_preserves_sandbox(self):
        build = (ROOT / 'make-app.command').read_text(encoding='utf-8')
        self.assertIn('Contents/MacOS/lualatex', build)
        self.assertIn('texlive-root.txt', build)
        self.assertIn('texlive-formats/lualatex.fmt', (ROOT / 'App' / 'InfiniteBlackboardApp.swift').read_text(encoding='utf-8'))
        self.assertIn('kpsewhich', build)
        self.assertIn('texlive-cnf', build)
        self.assertIn('HelperEntitlements.plist', build)
        app = (ROOT / 'App' / 'InfiniteBlackboardApp.swift').read_text(encoding='utf-8')
        self.assertIn('BLACKBOARD_LATEX', app)
        self.assertIn('TEXMFCNF', app)
        self.assertIn('TMPDIR', app)

    def test_entitlements_exactly_two(self):
        ent = plistlib.loads((ROOT / 'App' / 'Entitlements.plist').read_bytes())
        self.assertEqual(ent, {
            'com.apple.security.app-sandbox': True,
            'com.apple.security.files.user-selected.read-write': True,
        })

    def test_basic_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / 'lecture'
            prepare_basic_project(project)
            out = project / 'talk.html'
            x = self.run_converter([project / 'talk.tex', '--output', out, '--project-root', project])
            self.assertEqual(x.returncode, 0, x.stderr)
            generated = out.read_text(encoding='utf-8')
            self.assertIn('<math', generated)
            self.assertIn('section-fold-toggle', generated)
            self.assertIn('pin-drag-handle', generated)
            self.assertIn('data:image/png;base64,', generated)
            self.assertIn('<details', generated)

    def test_custom_pinbox_with_label_and_auto_events(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            source = project / 'talk.tex'
            source.write_text(r"""
\documentclass{article}
\usepackage{amsmath}
\newcommand{\pin}[1]{}
\newcommand{\unpin}[1]{}
\newenvironment{pinbox}[1][Memo]{\par\textbf{#1}\par}{\par}
\begin{document}
\section{Test}
\begin{pinbox}[Formula]
\label{pin:formula}
\begin{equation}
x^2+y^2=z^2
\end{equation}
\end{pinbox}
\pin{pin:formula}
Explanation.
\unpin{pin:formula}
\begin{pinbox}
Unlabelled reference.
\end{pinbox}
\end{document}
""", encoding='utf-8')
            html = project / 'talk.html'
            x = self.run_converter([source, '--output', html, '--project-root', project])
            self.assertEqual(x.returncode, 0, x.stderr)
            document = BeautifulSoup(html.read_text(encoding='utf-8'), 'html.parser')
            boxes = document.select('#board .pinbox')
            self.assertEqual(len(boxes), 2)
            self.assertEqual(boxes[0]['id'], 'pin:formula')
            self.assertEqual(boxes[0].select_one('.pinbox-title').get_text(), 'Formula')
            self.assertTrue(boxes[0].find('math'))
            self.assertTrue(boxes[1]['id'].startswith('blackboard-pinbox-'))
            self.assertEqual(len(document.select('.pin-event')), 2)
            self.assertIn('.pinbox,figure', html.read_text(encoding='utf-8'))
            self.assertIn('max="70"', html.read_text(encoding='utf-8'))
            self.assertIn('id="board-right-edge"', html.read_text(encoding='utf-8'))
            self.assertIn('max-width:none', html.read_text(encoding='utf-8'))

    def test_math_spacing_controls(self):
        # Inherit from font size instead of fixed-pixel margins.
        converter_style = (ROOT / 'Resources' / 'converter' / 'style.css').read_text(encoding='utf-8')
        self.assertIn('margin:var(--math-block-gap) auto', converter_style)
        self.assertIn('margin-inline:.075em', converter_style)
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / 'lecture'
            prepare_basic_project(project)
            out = project / 'talk.html'
            x = self.run_converter([project / 'talk.tex', '--output', out, '--project-root', project])
            self.assertEqual(x.returncode, 0, x.stderr)
            page = out.read_text(encoding='utf-8')
            self.assertIn('id="math-gap"', page)
            self.assertIn('id="math-gap-value"', page)
            self.assertIn('id="reset-math-gap"', page)
            self.assertIn('--math-block-gap', page)

    def test_compact_settings_and_collapsed_advanced(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / 'lecture'
            prepare_basic_project(project)
            out = project / 'talk.html'
            proc = self.run_converter([project / 'talk.tex', '--output', out, '--project-root', project])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            document = BeautifulSoup(out.read_text(encoding='utf-8'), 'html.parser')
            panel = document.select_one('#settings-panel')
            advanced = panel.select_one('details#advanced-settings')
            self.assertIsNotNone(advanced)
            self.assertFalse(advanced.has_attr('open'))
            self.assertIn('詳細設定', advanced.select_one('summary').get_text())
            self.assertIsNotNone(panel.select_one('#board-font-size'))
            self.assertIsNotNone(panel.select_one('#pin-font-size'))
            self.assertIsNotNone(panel.select_one('#board-right-edge'))
            self.assertIsNone(advanced.select_one('#board-right-edge'))
            self.assertIsNotNone(advanced.select_one('#math-gap'))
            self.assertIsNotNone(advanced.select_one('#theme-toggle'))
            for color in ['page','ink','accent']:
                self.assertIsNotNone(advanced.select_one('#color-'+color))
            self.assertIsNone(document.select_one('#toolbar #theme-toggle'))
            self.assertEqual(len(document.select('#theme-toggle')), 1)

    def test_citations_and_footnotes_from_project_bib(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            project=Path(tmp)
            (project/'refs.bib').write_text(
                '@book{demo2020,author={Doe, Jane},title={Example Book},year={2020},publisher={Sample Press}}\n'
                '@article{other2022,author={Smith, Joe},title={Example Article},year={2022},journal={Test Journal}}\n',
                encoding='utf-8')
            source=project/'talk.tex'
            source.write_text(
                '\\documentclass{article}\n\\begin{document}\n'
                '\\section{Text}\nFirst \\citep{demo2020}; then \\citet{other2022}.\n'
                'Extra \\cite{demo2020,other2022}.\n'
                'Footnote\\footnote{Formula $a^2+b^2=c^2$.}.\n'
                '\\bibliography{refs}\n\\end{document}', encoding='utf-8')
            out=project/'talk.html'
            result=self.run_converter([source,'--project-root',project])
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('引用 3 件 / 脚注 1 件 / 文献 2 件',result.stdout)
            dom=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            self.assertEqual(len(dom.select('.citation-link')),3)
            self.assertEqual(len(dom.select('.footnote-ref')),1)
            self.assertEqual(len(dom.select('.references-list>li')),2)
            self.assertEqual(dom.select('#board>section')[-1]['id'],'references')
            self.assertEqual(dom.select_one('#citation-style').find('option')['value'],'author-year')
            self.assertIsNotNone(dom.select_one('#footnote-tooltips'))
            self.assertIsNotNone(dom.select_one('#citation-tooltips'))
            self.assertIsNotNone(dom.select_one('#annotation-popover'))
            self.assertIn('<math',str(dom.select_one('section.footnotes')))

    def test_missing_bibliography_outside_project_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            project=root/'work';project.mkdir()
            (root/'private.bib').write_text('@book{secret,author={A},title={Secret},year={2020}}',encoding='utf-8')
            source=project/'talk.tex'
            source.write_text('\\documentclass{article}\\begin{document}\\cite{secret}\\bibliography{../private}\\end{document}',encoding='utf-8')
            proc=self.run_converter([source,'--project-root',project])
            self.assertNotEqual(proc.returncode,0)
            self.assertIn('プロジェクト外',proc.stderr)

    def test_nocite_all_and_addbibresource(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'refs.bib').write_text('@book{one2020,author={One, A},title={One},year={2020}}\n'
                                         '@book{two2021,author={Two, B},title={Two},year={2021}}',encoding='utf-8')
            src=root/'text.tex'
            src.write_text('\\documentclass{article}\\addbibresource{refs.bib}\\begin{document}'
                           'hello\\nocite{*}\\printbibliography\\end{document}',encoding='utf-8')
            result=self.run_converter([src,'--project-root',root])
            self.assertEqual(result.returncode,0,result.stderr)
            doc=BeautifulSoup(src.with_suffix('.html').read_text(), 'html.parser')
            self.assertEqual(len(doc.select('.references-list>li')),2)
            self.assertEqual(doc.select('#board > section')[-1]['id'],'references')

    def test_unterminated_pinbox_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'bad.tex'
            source.write_text('\\documentclass{article}\\begin{document}\\n'
                              '\\begin{pinbox}[Unclosed]\\nabc\\n\\end{document}\\n', encoding='utf-8')
            proc = self.run_converter([source])
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn('pinbox', proc.stderr)

    def test_outside_include_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / 'lecture'
            project.mkdir()
            (root / 'private.tex').write_text('PRIVATE_TEXT', encoding='utf-8')
            source = project / 'talk.tex'
            source.write_text('\\input{../private.tex}', encoding='utf-8')
            x = self.run_converter([source, '--project-root', project])
            self.assertNotEqual(x.returncode, 0)
            self.assertIn('プロジェクト外', x.stderr)
            self.assertNotIn('PRIVATE_TEXT', x.stderr)

    def test_output_outside_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / 'lecture'
            prepare_basic_project(project)
            out = root / 'output.html'
            x = self.run_converter([project / 'talk.tex', '--output', out, '--project-root', project])
            self.assertNotEqual(x.returncode, 0)
            self.assertFalse(out.exists())

    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pdftocairo'), 'TikZ requires TeX Live and Poppler')
    def test_tikz_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / 'lecture'
            prepare_basic_project(project)
            out = project / 'tikz_demo.html'
            x = self.run_converter([
                project / 'talk.tex', '--output', out, '--project-root', project,
                '--tikz-format', 'png', '--tikz-cache', project / '.blackboard-tikz-cache'
            ])
            self.assertEqual(x.returncode, 0, x.stderr)
            self.assertEqual(out.read_text(encoding='utf-8').count('class="tikz-image"'), 2)
            self.assertEqual(len(list((project/'.blackboard-tikz-cache').glob('*.png'))), 2)

    def test_starred_math_and_named_proof(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/'math.tex'
            src.write_text(r'''\documentclass{article}
\usepackage{amsmath,amsthm}
\begin{document}
\begin{proof}[$\mathcal{I}$が$\mathrm{(I3)}$を満たすこと]
前の文章。
\begin{equation*} a^2+b^2=c^2 \end{equation*}
次の文章。
\begin{align*}a&=b+c\\d&=e+f\end{align*}
\end{proof}
\end{document}
''',encoding='utf-8')
            x=self.run_converter([src,'--project-root',root])
            self.assertEqual(x.returncode,0,x.stderr)
            doc=BeautifulSoup(src.with_suffix('.html').read_text(encoding='utf-8'),'html.parser')
            blocks=doc.select('.blackboard-math-block')
            self.assertEqual([b['data-math-environment'] for b in blocks],['equation*','align*'])
            self.assertEqual(len(doc.select('details.fold-proof summary math')),2)
            self.assertEqual(len(doc.select('details.fold-proof .blackboard-math-block')),2)
            self.assertIn('a^2+b^2=c^2',blocks[0].math.annotation.text)
            self.assertIn('aligned',blocks[1].math.annotation.text)

    def test_nested_named_proof_keeps_prose_out_of_flex_summary(self):
        """Nested proof inside a theorem must not put its body in <summary>."""
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/'proof_in_example.tex'
            src.write_text(r'''\documentclass{article}
\usepackage{amsthm,amsmath,amssymb}
\newtheorem{examp}{例}
\newenvironment{exam}{\begin{examp}}{\end{examp}}
\begin{document}
\begin{exam}[サイクルマトロイド]
こちらは例の説明である．
\begin{proof}[$\mathcal{I}$が$\mathrm{(I3)}$を満たすこと]
$I,I'\in\mathcal{I}$としてどの$e\in I'\setminus I$についても
$G$の部分グラフが森にならないとすると，$|I|\geq |I'|$である．
従って連結成分の個数を比べれば結論を得る．
\end{proof}
\end{exam}
\end{document}
''',encoding='utf-8')
            x=self.run_converter([src,'--project-root',root])
            self.assertEqual(x.returncode,0,x.stderr)
            doc=BeautifulSoup(src.with_suffix('.html').read_text('utf-8'),'html.parser')
            proof=doc.select_one('details.fold-proof')
            self.assertIsNotNone(proof)
            summary=proof.find('summary',recursive=False)
            body=proof.select_one('.fold-body')
            self.assertIsNotNone(body)
            self.assertIn('を満たすこと',summary.get_text(' ',strip=True))
            self.assertNotIn('としてどの',summary.get_text(' ',strip=True))
            self.assertNotIn('連結成分の個数',summary.get_text(' ',strip=True))
            self.assertIn('としてどの',body.get_text(' ',strip=True))
            self.assertIn('連結成分の個数',body.get_text(' ',strip=True))
            self.assertGreaterEqual(len(body.select('math[display="inline"]')),4)
            self.assertEqual(len(summary.select('math[display="inline"]')),2)

    def test_local_package_static_math_macros(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/'math.tex'
            sty=root/'localvectors.sty'
            sty.write_text(r'''\ProvidesPackage{localvectors}
\newcommand{\vect}[1]{\mathbf{#1}}
\newcommand{\FF}{\mathbb{F}}
\DeclareMathOperator{\MyRank}{Rank}
''',encoding='utf-8')
            original=r'''\documentclass{article}
\usepackage{amsmath,amssymb,localvectors}
\begin{document}
Here $\vect{x}\in\FF$.
\begin{align*}
\MyRank(\vect{x}) &= 1\\
\vect{y} &= \vect{x}
\end{align*}
\end{document}
'''
            src.write_text(original,encoding='utf-8')
            x=self.run_converter([src,'--project-root',root])
            self.assertEqual(x.returncode,0,x.stderr)
            self.assertIn('ローカルパッケージ: localvectors.sty',x.stdout)
            doc=BeautifulSoup(src.with_suffix('.html').read_text(encoding='utf-8'),'html.parser')
            self.assertEqual(len(doc.select('.blackboard-math-block')),1)
            text=' '.join(m.get_text(' ',strip=True) for m in doc.select('math'))
            self.assertIn('𝐱',text)
            self.assertIn('𝔽',text)
            self.assertIn('Rank',text)
            self.assertEqual(src.read_text(encoding='utf-8'), original)

    def test_local_style_symlink_escaping_project_not_loaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            root=base/'lecture';root.mkdir()
            outside=base/'secret.sty'
            outside.write_text(r'\newcommand{\private}{private}', encoding='utf-8')
            (root/'secret.sty').symlink_to(outside)
            src=root/'talk.tex'
            src.write_text(r'\documentclass{article}\usepackage{secret}\begin{document}OK\end{document}', encoding='utf-8')
            x=self.run_converter([src,'--project-root',root])
            self.assertEqual(x.returncode,0,x.stderr)
            self.assertNotIn('ローカルパッケージ:',x.stdout)
            self.assertNotIn('private',src.with_suffix('.html').read_text(encoding='utf-8'))

    def test_font_choices_are_in_advanced_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            tex = project / 'font_test.tex'
            tex.write_text(r"""\documentclass{article}
\title{Math $\mathbb{R}$}
\author{Demo\thanks{Acknowledgement}}
\date{\today}
\begin{document}
\maketitle
\section{Text and math}
$\sum_{i=1}^{n}i$.
\end{document}
""", encoding='utf-8')
            html = project / 'font_test.html'
            result = self.run_converter([tex, '-o', html, '--project-root', project])
            self.assertEqual(result.returncode, 0, result.stderr)
            output = html.read_text(encoding='utf-8')
            self.assertIn('id="body-font-family"', output)
            self.assertIn('id="math-font-family"', output)
            self.assertIn('value="mincho"', output)
            self.assertIn('value="latinmodern"', output)
            self.assertIn('class="advanced-settings"', output)
            self.assertIn('math-font-stack', output)
            self.assertIn('title-thanks-ref', output)
            self.assertIn('math display="inline"', output)
            self.assertNotIn('\\today', output)


    def test_math_placeholder_in_div_and_nested_inline_markup(self):
        """Pandoc may place a math token outside a paragraph."""
        import importlib.util
        from bs4 import BeautifulSoup
        spec = importlib.util.spec_from_file_location('blackboard_place_math_test', str(CONVERTER))
        converter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(converter)
        token = 'BLACKBOARDMATHBLOCK00000END'
        cases = [
            (f'<section><div class="proof">before {token} after</div></section>', 'div.proof'),
            (f'<ul><li>before <strong>nested {token} last</strong> after</li></ul>', 'li'),
            (f'<div><p>left <em>inside {token} outside</em> right</p></div>', 'div'),
            (f'<div class="center">{token}</div>', 'div.center'),
            (f'<section><h2>title {token} continues</h2></section>', 'section'),
        ]
        for source, selector in cases:
            with self.subTest(source=source):
                soup = BeautifulSoup(source, 'html.parser')
                node = next(n for n in soup.find_all(string=True) if token in str(n))
                box = soup.new_tag('div', attrs={'class':'blackboard-math-block'})
                math = soup.new_tag('math', attrs={'display':'block'})
                math.string = 'x=y'
                box.append(math)
                converter.insert_math_block_at_token(soup, node, token, box)
                self.assertEqual(len(soup.select('.blackboard-math-block')), 1)
                self.assertEqual(len(soup.select(selector + ' .blackboard-math-block')), 1)
                self.assertEqual(len(soup.select('p div, span div, em div, strong div, h2 div')), 0)
                self.assertNotIn(token, str(soup))
                if 'before' in source:
                    self.assertIn('before', soup.get_text(' ',strip=True))
                if 'after' in source:
                    self.assertIn('after', soup.get_text(' ',strip=True))

    @unittest.skipUnless(shutil.which('pandoc'), 'Pandoc integration needed')
    def test_starred_math_placeholder_in_non_paragraph_contexts(self):
        """Restore starred math in proof and list containers end to end."""
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / 'math_placement.tex'
            src.write_text(r"""\documentclass{article}
\usepackage{amsmath,amsthm}
\begin{document}
\section{Section}
\begin{proof}
Before formula.
\begin{align*}
a &= b+c\\
d &= e+f
\end{align*}
After formula.
\end{proof}
\begin{itemize}
\item First
\begin{equation*}
x^2 = y^2
\end{equation*}
\item Last
\end{itemize}
\end{document}
""", encoding='utf-8')
            output = root / 'math_placement.html'
            result = self.run_converter([src, '-o', output, '--project-root', root])
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            soup = BeautifulSoup(output.read_text(encoding='utf-8'), 'html.parser')
            self.assertEqual(len(soup.select('#board .blackboard-math-block')), 2)
            self.assertIsNotNone(soup.select_one('details.fold-proof .blackboard-math-block'))
            self.assertIsNotNone(soup.select_one('#board li .blackboard-math-block'))
            self.assertNotIn('BLACKBOARDMATHBLOCK', soup.get_text())
            self.assertFalse(soup.select('p .blackboard-math-block'))


    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pdftocairo'), 'TikZ requires TeX Live and Poppler')
    def test_tikz_3dplot_package_and_camera_from_preamble(self):
        """Maintain package + camera angle while omitting class metadata."""
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/'figure.tex'
            src.write_text(r'''\documentclass[a4paper,12pt]{amsart}
\usepackage{tikz-3dplot}
\tdplotsetmaincoords{70}{110}
\address[Example]{Institute}
\journal{}
\DeclareMathOperator{\rank}{rank}
\begin{document}
\begin{tikzpicture}[tdplot_main_coords,scale=1.5,->]
\draw (0,0,0)--(1,0,0);
\draw (0,0,0)--(0,1,0);
\draw (0,0,0)--(0,0,1);
\end{tikzpicture}
\end{document}
''', encoding='utf-8')
            out=root/'figure.html'
            proc=self.run_converter([src,'-o',out,'--project-root',root])
            self.assertEqual(proc.returncode,0,proc.stdout + proc.stderr)
            soup=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            self.assertEqual(len(soup.select('img.tikz-image')),1)
            self.assertTrue(soup.select_one('img.tikz-image').get('src','').startswith('data:image/png;base64,'))

    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pdftocairo'), 'TikZ requires TeX Live and Poppler')
    def test_tikz_3dplot_camera_in_body_and_implicit_package(self):
        """Auto-load tikz-3dplot for a key and preserve body-specified view."""
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/'camera.tex'
            src.write_text(r'''\documentclass{article}
\begin{document}
\tdplotsetmaincoords{65}{105}
\begin{tikzpicture}[tdplot_main_coords,scale=1.5,->]
\draw (0,0,0)--(1,0,0);
\draw (0,0,0)--(0,1,0);
\draw (0,0,0)--(0,0,1);
\end{tikzpicture}
\end{document}
''', encoding='utf-8')
            out=root/'camera.html'
            proc=self.run_converter([src,'-o',out,'--project-root',root])
            self.assertEqual(proc.returncode,0,proc.stdout + proc.stderr)
            self.assertIn('tikz-3dplot を一時描画用に読み込みます',proc.stdout)
            self.assertNotIn('角度が原稿に見つかりません',proc.stderr)
            soup=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            self.assertEqual(len(soup.select('img.tikz-image')),1)


    def test_tikz_operator_redeclaration_temp_preamble(self):
        """Existing \Im and class-specific \thethmAref need a standalone-safe form."""
        import importlib.util
        spec=importlib.util.spec_from_file_location('ib_math_operator_fix',str(CONVERTER))
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        source=(r'\documentclass{amsart}' + '\n'
                + r'\usepackage{amsmath,tikz}' + '\n'
                + r'\DeclareMathOperator{\Im}{\mathrm{Im}}' + '\n'
                + r'\renewcommand{\thethmAref}{A}' + '\n'
                + r'\begin{document}' + '\n'
                + r'\begin{tikzpicture}\node {$\Im$};\end{tikzpicture}' + '\n'
                + r'\end{document}')
        preamble, _, _=module.prepare_tikz_render_context(source, 'lualatex')
        self.assertEqual(preamble.count(r'\documentclass'),1)
        self.assertIn(r'\let\Im\relax',preamble)
        self.assertIn(r'\DeclareMathOperator{\Im}{\mathrm{Im}}',preamble)
        self.assertIn(r'\ifdefined\thethmAref',preamble)
        self.assertIn(r'\newcommand{\thethmAref}{A}',preamble)
        self.assertNotIn(r'\documentclass{amsart}',preamble)

    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pandoc') and shutil.which('pdftocairo'),
                         'TikZ rendering regression requires TeX, Pandoc, Poppler')
    def test_tikz_operator_redeclaration_end_to_end(self):
        """Regression: \Im + paper-class metadata + class-specific renewals."""
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/'im.tex'
            src.write_text(r"""\documentclass[a4paper,12pt]{amsart}
\usepackage{amsmath,amssymb}
\usepackage{tikz}
\journal{}
\address[First Author]{Institute}
\DeclareMathOperator{\Im}{\mathrm{Im}}
\renewcommand{\thethmAref}{A}
\begin{document}
\begin{tikzpicture}
\node[draw] at (0,0) {$\Im(A)$};
\end{tikzpicture}
\end{document}
""",encoding='utf-8')
            out=root/'im.html'
            result=self.run_converter([src,'-o',out,'--project-root',root])
            self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)
            self.assertIn('data:image/png;base64,',out.read_text(encoding='utf-8'))
            self.assertIn(r'\DeclareMathOperator{\Im}{\mathrm{Im}}',src.read_text(encoding='utf-8'))

    def test_figure_zoom_allows_horizontal_scroll(self):
        script=(ROOT/'Resources/converter/controls.js').read_text(encoding='utf-8')
        css=(ROOT/'Resources/converter/style.css').read_text(encoding='utf-8')
        self.assertIn("img.style.maxWidth='none'",script)
        self.assertIn('overflow-x:auto',css)
        self.assertIn('max-height:none',css)
        build=(ROOT/'make-app.command').read_text(encoding='utf-8')
        app=(ROOT/'App/InfiniteBlackboardApp.swift').read_text(encoding='utf-8')
        self.assertIn('App/PDFToPNG.swift',build)
        self.assertIn('BLACKBOARD_PDF_RENDERER',app)

    def test_inline_relax_math_is_converted_without_touching_original(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            project=Path(tmp)
            src=project/'inline.tex'
            original=(r'\documentclass{article}'+'\n'+r'\begin{document}'+'\n'
                      +r'The quotient $\mathbb{K}^E/\relax\alpha$ and '
                      +r'$\{\beta_i \in \mathbb{K}^E/\relax\alpha \mid i\in E\}$.'+'\n'
                      +r'\end{document}')
            src.write_text(original,encoding='utf-8')
            out=project/'inline.html'
            proc=self.run_converter([src,'--output',out,'--project-root',project])
            self.assertEqual(proc.returncode,0,proc.stderr)
            soup=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            board=soup.select_one('#board')
            self.assertEqual(len(board.select('math[display="inline"]')),2)
            self.assertFalse(board.select('span.math.inline'))
            self.assertNotIn(r'\relax',board.get_text())
            self.assertEqual(src.read_text(encoding='utf-8'),original)

    def test_large_mathml_operators_are_not_auto_enlarged(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            project=Path(tmp)
            src=project/'operator.tex'
            src.write_text(r'''\documentclass{article}
\begin{document}
\begin{equation}
D_S=D_E+\bigoplus_{i\in E\setminus S}W/H_i.
\end{equation}
\end{document}
''',encoding='utf-8')
            out=project/'operator.html'
            proc=self.run_converter([src,'--output',out])
            self.assertEqual(proc.returncode,0,proc.stderr)
            soup=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            ops=soup.select('#board math mo[data-blackboard-large-operator="true"]')
            self.assertTrue(ops)
            self.assertTrue(all(x.get('largeop')=='false' for x in ops))
            self.assertTrue(any(x.get_text(strip=True)=='⨁' for x in ops))

    def test_pandoc_inline_fallback_is_offline_mathjax_ready(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            project=Path(tmp)
            src=project/'unknown.tex'
            src.write_text('\\documentclass{article}\n\\begin{document}\n'
                           r'Before $\blackboardUnknown{a}$ after.'
                           '\n\\end{document}\n',encoding='utf-8')
            out=project/'unknown.html'
            proc=self.run_converter([src,'--output',out])
            self.assertEqual(proc.returncode,0,proc.stderr)
            soup=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            fallback=soup.select_one('#board span.math.inline.blackboard-math-fallback')
            self.assertIsNotNone(fallback)
            self.assertEqual(fallback.get('data-display-tex'),'false')
            self.assertIn(r'\blackboardUnknown',fallback.text)

    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pdftocairo') and shutil.which('pandoc'),
                         'TikZ integration needs TeX, Poppler and Pandoc')
    def test_display_tikz_is_rasterized_at_presentation_width(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            project=Path(tmp)
            src=project/'wide.tex'
            src.write_text(r'''\documentclass{article}
\usepackage{tikz}
\begin{document}
\begin{tikzpicture}
\draw[->] (0,0)--(1,0) node[right] {$x$};
\end{tikzpicture}
\end{document}
''',encoding='utf-8')
            out=project/'wide.html'
            proc=self.run_converter([src,'--output',out,'--project-root',project])
            self.assertEqual(proc.returncode,0,proc.stderr)
            rasters=list((project/'.blackboard-tikz-cache').glob('rendered_*.png'))
            self.assertEqual(len(rasters),1)
            import struct
            data=rasters[0].read_bytes()
            self.assertEqual(data[:8],b'\x89PNG\r\n\x1a\n')
            width,height=struct.unpack('>II',data[16:24])
            # Preserve the authored PDF geometry. Increase raster DPI rather
            # than forcing a 2400px wide PNG around a tiny drawing.
            self.assertGreaterEqual(width,300)
            self.assertGreater(height,0)
            soup=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            self.assertIsNotNone(soup.select_one('#board .rendered-tikz-block img.tikz-image'))
            self.assertIn('data-tikz-pdf-width-pt',str(soup.select_one('#board .rendered-tikz-block img.tikz-image')))
            self.assertIn('85*scale/100',soup.select('script')[-1].text)

    def test_memo_rendering_and_editing_are_mutually_exclusive(self):
        css=(ROOT/'Resources/converter/style.css').read_text(encoding='utf-8')
        js=(ROOT/'Resources/converter/controls.js').read_text(encoding='utf-8')
        self.assertIn('.memo-card.is-editing .memo-preview-wrap {display:none}',css)
        self.assertIn('.memo-card:not(.is-editing) .memo-preview-wrap {display:block}',css)
        self.assertIn('if(!editing) renderMemo(memo)',js)



    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pdftocairo') and shutil.which('pandoc'),
                         'Inline TikZ integration needs TeX, Pandoc, Poppler')
    def test_inline_tikz_scales_to_70pt_with_hires_raster(self):
        """The 12--70pt type slider must scale inline TikZ without degrading PNG quality."""
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            src = project / 'inline.tex'
            original = (r'\documentclass{article}' + '\n' +
                        r'\usepackage{tikz}' + '\n' +
                        r'\begin{document}' + '\n' +
                        r'Inline \tikz[baseline=(N.base)]{\node[draw] (N) {$x$};} graphic.' + '\n' +
                        r'\end{document}' + '\n')
            src.write_text(original, encoding='utf-8')
            out = project / 'inline.html'
            proc = self.run_converter([src, '--output', out, '--project-root', project])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            html = out.read_text(encoding='utf-8')
            soup = BeautifulSoup(html, 'html.parser')
            img = soup.select_one('#board .inline-rendered-fragment img.tikz-image')
            self.assertIsNotNone(img)
            self.assertGreaterEqual(int(img['data-tikz-raster-dpi']), 600)
            self.assertGreater(float(img['data-tikz-pdf-width-pt']), 0)
            # Raster resolution is now governed by vector-PDF pixel target,
            # not by a hardcoded DPI which scales tiny figures insufficiently.
            js = soup.select('script')[-1].text
            self.assertIn('img.style.width=', js)
            self.assertIn('emWidth', js)
            self.assertIn('--board-font-size', js)
            self.assertIn('max="70"', html)
            self.assertEqual(src.read_text(encoding='utf-8'), original)


    def test_ruled_tabular_preserves_rules_shortstack_and_columns(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/'t.tex'
            src.write_text(r'''\documentclass{article}
\begin{document}
\begin{tabular}{c|ccc}
Header & Left & Right \\
\hline\hline
A&\shortstack{one\\two}&B\\
\hline
C&D&E\\
\hline
\end{tabular}
\end{document}''',encoding='utf-8')
            out=root/'t.html'
            res=self.run_converter([src,'-o',out,'--project-root',root])
            self.assertEqual(res.returncode,0,res.stderr)
            soup=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            t=soup.select_one('.blackboard-ruled-table')
            self.assertIsNotNone(t)
            self.assertEqual(len(t.select('tr')),3)
            self.assertTrue(all(len(row.find_all('td',recursive=False))==3 for row in t.select('tr')))
            self.assertIn('blackboard-hrule-top',t.select('tr')[1].select_one('td')['class'])
            self.assertEqual(len(t.select('br')),1)
            self.assertIn('blackboard-vrule-left',t.select('tr')[1].select('td')[1]['class'])

    def test_zcref_links_and_math_environments(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/'t.tex'
            src.write_text(r'''\documentclass{article}
\usepackage{amsthm,amsmath}
\newtheorem{theorem}{Theorem}
\let\Im\relax
\DeclareMathOperator{\Im}{Im}
\begin{document}
\begin{theorem}\label{thm:x} Test $\Im(A)$.\end{theorem}
See \zcref{thm:x}, \cref{thm:x} and \ref{thm:x}.
\begin{gather*}
f(x)=\begin{cases}x & x\geq0\\0&x<0\end{cases}\\
g(x)=x^2.
\end{gather*}
\end{document}''',encoding='utf-8')
            out=root/'t.html'
            res=self.run_converter([src,'-o',out,'--project-root',root])
            self.assertEqual(res.returncode,0,res.stderr)
            soup=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            self.assertEqual(len(soup.select('a.crossref-link')),3)
            self.assertTrue(all(x['href'].startswith('#thm') for x in soup.select('a.crossref-link')))
            self.assertFalse(soup.select('.crossref-missing'))
            self.assertIn('gather',out.read_text(encoding='utf-8'))
            self.assertTrue(soup.select('math'))

    @unittest.skipUnless((ROOT/'tests'/'fixtures'/'kbordermatrix.sty').is_file(),
                         'The original external .sty is only available in the private QA workspace')
    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pdftocairo') and shutil.which('pandoc'),
                         'TeX image fallback needs LuaLaTeX, Poppler and Pandoc')
    def test_local_kbordermatrix_in_math_is_an_image(self):
        import base64
        from bs4 import BeautifulSoup
        import struct
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            shutil.copyfile(ROOT/'tests'/'fixtures'/'kbordermatrix.sty',root/'kbordermatrix.sty')
            source=root/'matrix.tex'
            source.write_text(r'''\documentclass{article}
\usepackage{amsmath,kbordermatrix}
\begin{document}
\begin{equation*}
A=\kbordermatrix{&e_1&e_2\\&1&0\\&0&1}.
\end{equation*}
\end{document}''',encoding='utf-8')
            html=root/'matrix.html'
            proc=self.run_converter([source,'-o',html,'--project-root',root])
            self.assertEqual(proc.returncode,0,proc.stderr)
            soup=BeautifulSoup(html.read_text(encoding='utf-8'),'html.parser')
            imgs=soup.select('#board img.tabular-math-image')
            self.assertEqual(len(imgs),1)
            data=base64.b64decode(imgs[0]['src'].split(',')[1])
            self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n')
            width,_=struct.unpack('>II',data[16:24])
            self.assertGreater(width,300)
            self.assertFalse(soup.select('pre.blackboard-math-fallback'))

    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pdftocairo') and shutil.which('pandoc'),
                         'TikZ diagram needs LuaLaTeX, Poppler and Pandoc')
    def test_japanese_tikz_labels_are_retained_in_tightly_cropped_png(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest('Pillow not required for converter; image bounds QA skipped')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/'label.tex'
            src.write_text(r'''\documentclass{article}
\usepackage{tikz}
\begin{document}
\begin{tikzpicture}
\node[draw] (a) at (0,0) {独立集合};
\node[draw] (b) at (8,0) {全域集合};
\draw[->] (a)--node[above]{極大元} (b);
\end{tikzpicture}
\end{document}''',encoding='utf-8')
            out=root/'label.html'
            proc=self.run_converter([src,'-o',out,'--project-root',root])
            self.assertEqual(proc.returncode,0,proc.stderr)
            pngs=list((root/'.blackboard-tikz-cache').glob('rendered_*.png'))
            self.assertEqual(len(pngs),1)
            im=Image.open(pngs[0]).convert('RGBA')
            box=im.getchannel('A').getbbox()
            self.assertIsNotNone(box)
            # The content has a small safety margin but is no longer a tiny
            # diagram surrounded by hundreds of pixels of empty PDF canvas.
            self.assertGreaterEqual(box[0],4)
            self.assertGreaterEqual(box[1],4)
            self.assertGreaterEqual(im.width-box[2],4)
            self.assertGreaterEqual(im.height-box[3],4)
            self.assertLess(box[0],35)
            self.assertLess(box[1],35)
            self.assertGreater(im.width, 600)
            self.assertIn('data-tikz-pdf-width-pt',out.read_text(encoding='utf-8'))

    def test_cropped_png_preserves_all_ink_and_small_bleed(self):
        from PIL import Image,ImageDraw
        import importlib.util
        spec=importlib.util.spec_from_file_location('ib_crop_test', str(CONVERTER))
        convert=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(convert)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'croppable.png'
            image=Image.new('RGBA',(420,310),(255,255,255,0))
            draw=ImageDraw.Draw(image)
            draw.line((150,100,281,210), fill=(10,45,80,255), width=2)
            draw.text((200,80),'L',fill=(0,0,0,255))
            image.save(p)
            original=image.getchannel('A').getbbox()
            crop_box=convert._crop_png_content(p)
            result=Image.open(p).convert('RGBA')
            ink=result.getchannel('A').getbbox()
            self.assertIsNotNone(crop_box)
            self.assertGreater(result.width,100)
            self.assertLess(result.width,160)
            self.assertGreaterEqual(ink[0],4)
            self.assertGreaterEqual(ink[1],4)
            self.assertGreaterEqual(result.width-ink[2],4)
            self.assertGreaterEqual(result.height-ink[3],4)

    def test_crop_keeps_opaque_white_background_and_dark_labels(self):
        from PIL import Image,ImageDraw
        import importlib.util
        spec=importlib.util.spec_from_file_location('ib_crop_test', str(CONVERTER))
        convert=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(convert)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'white.png'
            image=Image.new('RGB',(500,400),'white')
            draw=ImageDraw.Draw(image)
            draw.line((180,150,300,180), fill='black', width=1)
            image.save(p)
            convert._crop_png_content(p)
            result=Image.open(p)
            self.assertLess(result.width,150)
            self.assertLess(result.height,60)

    def test_eqref_appendix_cases_and_gather_roundtrip(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            source=root/'appendix.tex'
            source.write_text(r'''\documentclass{article}
\usepackage{amsmath,amssymb}
\begin{document}
\section{Main}
\begin{equation}\label{eq:first} a=b\end{equation}
\begin{equation*} b=c\end{equation*}
\begin{gather}\label{eq:cases}
f(x)=\begin{cases}x&x>0\\0&x\leq0\end{cases}
\end{gather}
Compare \eqref{eq:first}, \eqref{eq:cases} and \ref{eq:cases}.
\appendix
\section{Supplement}\label{app:supp}
See \ref{app:supp} and \eqref{eq:first}.
\end{document}''', encoding='utf-8')
            out=root/'appendix.html'
            proc=self.run_converter([source,'-o',out,'--project-root',root])
            self.assertEqual(proc.returncode,0,proc.stderr)
            soup=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            links={x.get('data-ref-label'):x.get_text(' ',strip=True) for x in soup.select('a.crossref-link')}
            self.assertEqual(links['eq:first'],'(1)')
            self.assertIn('(2)',[x.get_text(' ',strip=True) for x in soup.select('a.crossref-link[data-ref-label="eq:cases"]')])
            self.assertEqual(links['app:supp'],'A')
            self.assertEqual(len(soup.select('math[data-blackboard-equation-number]')),2)
            self.assertTrue(soup.select('math mtable'))
            self.assertTrue(soup.select('section.blackboard-appendix h1'))
            self.assertIn('付録 A',soup.select_one('section.blackboard-appendix h1').get_text())

    def test_noninline_figure_sizing_applies_in_proof_and_math_blocks(self):
        js=(ROOT/'Resources/converter/controls.js').read_text(encoding='utf-8')
        self.assertIn("'figure, .rendered-tikz-block, .rendered-math-image-block, .blackboard-math-block'",js)
        self.assertIn("range.max='600'",js)
        self.assertIn('85*scale/100',js)
        self.assertIn('initInlineTikzSizing()',js)

    def test_colored_inline_math_uses_semantic_html_without_white_png_margin(self):
        from bs4 import BeautifulSoup
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            source=root/'color.tex'
            source.write_text(r'''\documentclass{article}
\usepackage{xcolor,amsmath}
\begin{document}
Text $1\colorbox{black}{\textcolor{white}{1}}0$ and
$\colorbox{yellow}{$x+y$}$.
\end{document}''',encoding='utf-8')
            out=root/'color.html'
            proc=self.run_converter([source,'-o',out,'--project-root',root])
            self.assertEqual(proc.returncode,0,proc.stderr)
            soup=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            boxes=soup.select('.blackboard-tex-colorbox')
            self.assertEqual(len(boxes),2)
            self.assertEqual(len(soup.select('.blackboard-colored-inline-math')),2)
            self.assertTrue(all(box.find('math') for box in boxes))
            self.assertFalse(soup.select('img.tex-only-math-image.inline-fragment'))
            self.assertFalse(soup.select('.blackboard-math-fallback'))
            self.assertIn('background-color:black',boxes[0]['style'])
            self.assertIn('background-color:yellow',boxes[1]['style'])

    def test_math_images_follow_formula_width_not_figure_full_width(self):
        js=(ROOT/'Resources/converter/controls.js').read_text(encoding='utf-8')
        self.assertIn('if(mathImage)',js)
        self.assertIn('widthPt/10*4.0',js)
        self.assertIn('else if(blockTikz)',js)
        self.assertIn('tikzPdfWidthPt',js)

    @unittest.skipUnless(shutil.which('lualatex') and shutil.which('pdftocairo'),
                         'Two-pass PDF crop test requires LuaLaTeX and Poppler')
    def test_pdf_ink_not_page_box_determines_raster_width(self):
        # A PDF page can be very wide while an individual graph occupies a
        # few percent of it. Even then the PNG must contain real, sharp ink.
        import importlib.util
        from PIL import Image
        spec = importlib.util.spec_from_file_location('ib_two_pass_qa', str(CONVERTER))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        head = (r'\documentclass[border=3pt]{standalone}'+'\n'
                +r'\usepackage{tikz}'+'\n'+r'\begin{document}'+'\n')
        body = (r'\begin{tikzpicture}'+'\n'
                +r'\path[use as bounding box] (0,0) rectangle (30,20);'+'\n'
                +r'\node[draw] at (15,10) {TEST};'+'\n'
                +r'\end{tikzpicture}')
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            rendered=module.render_standalone_fragment(body,head,root,
                fmt='png',dpi=600,target_width_px=3000,version_tag='two-pass-crop-qa-v2')
            with Image.open(rendered) as im:
                self.assertGreaterEqual(im.width,1800)
                self.assertGreaterEqual(im.height,500)
            geometry=json.loads(rendered.with_name(rendered.name+'.pdfsize.json').read_text())
            self.assertLess(geometry['content_width_pt'],geometry['pdf_width_pt']/4)

    def test_mac_quartz_helper_is_two_pass_vector_renderer(self):
        swift=(ROOT/'App/PDFToPNG.swift').read_text(encoding='utf-8')
        self.assertIn('BLACKBOARD_PROBE_CONTENT_PX',swift)
        self.assertIn('BLACKBOARD_OUTPUT_SIZE_PX',swift)
        self.assertIn('output.concatenate(probeTransform)',swift)
        self.assertIn('Double(requestedContentWidth)',swift)

    def test_vector_tikz_pdf_is_rasterized_at_screen_quality(self):
        from bs4 import BeautifulSoup
        from PIL import Image
        import base64, io
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            source=root/'small.tex'
            source.write_text(r'''\documentclass{article}
\usepackage{tikz,amsmath}
\begin{document}
\begin{figure}
\begin{tikzpicture}\draw (0,0) rectangle (1,1);\node at (.5,.5) {$x$};\end{tikzpicture}
\end{figure}
\[A=\tikz{\node[draw] {$B$};}\]
\end{document}''',encoding='utf-8')
            out=root/'small.html'
            proc=self.run_converter([source,'-o',out,'--project-root',root])
            self.assertEqual(proc.returncode,0,proc.stderr)
            soup=BeautifulSoup(out.read_text(encoding='utf-8'),'html.parser')
            imgs=soup.select('img.tikz-image')
            self.assertGreaterEqual(len(imgs),2)
            for img in imgs:
                bitmap=Image.open(io.BytesIO(base64.b64decode(img['src'].split(',',1)[1])))
                self.assertGreaterEqual(bitmap.width,2000)
            js=(ROOT/'Resources/converter/controls.js').read_text(encoding='utf-8')
            self.assertIn('tikzPdfWidthPt',js)


if __name__ == '__main__':
    unittest.main()

