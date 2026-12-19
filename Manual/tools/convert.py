#!/usr/bin/env python3
"""LaTeX -> Infinite Blackboard (single, offline-ready HTML).

Requirements: Python >=3.9, pandoc, beautifulsoup4.
Example: python3 convert.py talk.tex -o talk.html

This is a Pandoc-based structural converter, not a general TeX compiler.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import base64
import html
import json
import os
import platform
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

# Prefer the complete, bundled pure-Python dependencies. This also makes the
# command-line converter self-contained when run outside the macOS app.
VENDOR = Path(__file__).resolve().parent / "vendor"
if (VENDOR / "bs4" / "__init__.py").is_file():
    sys.path.insert(0, str(VENDOR))
try:
    from bs4 import BeautifulSoup
except ImportError as exc:
    raise SystemExit(
        f"beautifulsoup4の読み込みに失敗しました: {exc}\n"
        "Macアプリの場合は、内蔵パッケージが揃った最新版から再ビルドしてください。"
    ) from exc

ROOT = Path(__file__).resolve().parent
PIN_ENVS = ('theorem','definition','proposition','lemma','corollary','example','remark','pinbox')
MEDIA_TYPES = {
    '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp',
}


def ensure_within_project(path: Path, project_root: Path | None) -> None:
    """Reject external and symlink-escaped input paths when app supplies a project root."""
    if project_root is None:
        return
    root = project_root.resolve()
    resolved = path.resolve()
    if not resolved.is_relative_to(root):
        raise PermissionError(
            f'プロジェクト外へのアクセスは許可されていません: {resolved}（許可範囲: {root}）'
        )


def expand_inputs(path: Path, seen: tuple[Path, ...] = (), project_root: Path | None = None) -> tuple[str, set[Path]]:
    """Resolve plain \\input{...} and \\include{...} relative to the containing file."""
    path = path.resolve()
    ensure_within_project(path, project_root)
    if path in seen:
        raise ValueError(f"\\input が循環参照しています: {' → '.join(map(str, (*seen, path)))}")
    if not path.is_file():
        raise FileNotFoundError(f"LaTeXファイルが見つかりません: {path}")
    src = path.read_text(encoding='utf-8-sig')
    files = {path}
    pattern = re.compile(r'\\(?:input|include)\s*\{([^{}]+)\}')

    def replace(match: re.Match[str]) -> str:
        requested = (path.parent / match.group(1)).resolve()
        if not requested.suffix:
            requested = requested.with_suffix('.tex')
        content, child_files = expand_inputs(requested, (*seen, path), project_root)
        files.update(child_files)
        return '\n' + content + '\n'

    result = []
    for line in src.splitlines(keepends=True):
        # Skip full-line LaTeX comments. Inline commented-out includes are not supported.
        if line.lstrip().startswith('%'):
            result.append(line)
        else:
            result.append(pattern.sub(replace, line))
    return ''.join(result), files


def extract_braced_command(source: str, name: str) -> str | None:
    """Read a balanced top-level metadata argument such as \\title{...}."""
    match = re.search(r'\\' + name + r'\s*\{', source)
    if not match:
        return None
    pos = match.end()
    depth = 1
    while pos < len(source):
        if source[pos] == '{' and (pos == 0 or source[pos-1] != '\\'):
            depth += 1
        if source[pos] == '}' and (pos == 0 or source[pos-1] != '\\'):
            depth -= 1
            if depth == 0:
                return source[match.end():pos]
        pos += 1
    return None


def plain_metadata(value: str | None) -> str:
    if not value:
        return ''
    value = value.replace('\\\\', ' · ')
    value = re.sub(r'\\(?:textbf|textit|emph|textrm|textsf)\{([^{}]*)\}', r'\1', value)
    value = re.sub(r'\\(?:and|quad|qquad)\b', ' ', value)
    return value.strip()


# Class-aware theorem mapping.  Pandoc expands many custom wrappers and emits
# the underlying environment as a CSS class (e.g. .theo or .defin). The TeX
# theoremstyle determines PDF typography, not HTML typography; this mapping
# preserves the authored theorem headings, optional titles, and labels.
_THEOREM_KIND_FROM_TITLE = {
    '定理':'theorem', '定義':'definition', '命題':'proposition',
    '補題':'lemma', '系':'corollary', '例':'example',
    '注意':'remark', '問題':'question', '記号':'notation',
    '予想':'conjecture',
}


def strip_latex_comment_environments(source: str) -> str:
    """Hide inactive comment environments from Pandoc without editing the .tex.

    Pandoc's LaTeX reader does not necessarily implement the comment package,
    so declarations within \begin{comment} may override live declarations.
    """
    masked = _comment_mask(source)
    spans = list(re.finditer(r'\\begin\s*\{comment\}[\s\S]*?\\end\s*\{comment\}', masked))
    for match in reversed(spans):
        chunk = source[match.start():match.end()]
        source = (source[:match.start()] + ''.join('\n' if c == '\n' else ' ' for c in chunk)
                  + source[match.end():])
    return source


def active_reference_preamble(source: str) -> str:
    """Preamble visible to LaTeX, not dormant comment environments.

    This is deliberately a static reader, not a full TeX interpreter.  Never
    execute untrusted source just to discover reference labels.
    """
    preamble = _comment_mask(source.split(r'\begin{document}', 1)[0])
    # The environment is loaded by the author's `comment` package.  A
    # commented-out \begin{comment} has already been masked above.
    for env in ('comment', 'verbatim', 'Verbatim'):
        preamble = re.sub(r'\\begin\s*\{' + env + r'\}[\s\S]*?\\end\s*\{' + env + r'\}',
                          lambda m: ''.join('\n' if c == '\n' else ' ' for c in m.group()),
                          preamble)
    return preamble


def discover_reference_name_overrides(source: str) -> dict[tuple[str, str], str]:
    """Read simple cleveref/autoref type names from the active preamble.

    Explicit names supersede the document language; complex macro expansion
    and full zref-clever type configurations remain out of scope.
    """
    preamble = active_reference_preamble(source)
    names: dict[tuple[str, str], str] = {}
    for match in re.finditer(
        r'\\(?P<command>crefname|Crefname)\s*\{(?P<type>[^{}]+)\}'
        r'\s*\{(?P<single>[^{}]+)\}\s*\{[^{}]*\}', preamble
    ):
        names[(match.group('command'), match.group('type').strip())] = match.group('single').strip()
    for match in re.finditer(
        r'\\(?:renewcommand|newcommand|providecommand)\s*'
        r'\{\\(?P<type>[A-Za-z]+)autorefname\}\s*\{(?P<name>[^{}]+)\}', preamble
    ):
        names[('autoref', match.group('type'))] = match.group('name').strip()
    return names


def discover_theorem_environments(source: str) -> dict[str, tuple[str,str,bool]]:
    """Recognize declared amsthm environments, including wrapped aliases.

    Returns class/name -> (semantic kind, printed heading, normal body font).
    Only TeX declarations are read; no macros are evaluated or executed.
    """
    preamble = active_reference_preamble(source)
    declared: dict[str, tuple[str,str,bool]] = {}
    # Track current theoremstyle in declaration order. The direct style
    # syntax in the question uses \normalfont; Pandoc will ignore its body style.
    custom_normal_styles = set()
    for m in re.finditer(r'\\newtheoremstyle\s*\{([^{}]+)\}', preamble):
        end = preamble.find(r'\theoremstyle', m.end())
        between = preamble[m.end():end if end != -1 else len(preamble)]
        if r'\normalfont' in between:
            custom_normal_styles.add(m.group(1))
    pattern = re.compile(
        r'\\theoremstyle\s*\{(?P<style>[^{}]+)\}'
        r'|\\newtheorem\*?\s*\{(?P<name>[^{}]+)\}'
        r'\s*(?:\[[^\]]*\]\s*)?\{(?P<title>[^{}]+)\}'
    )
    style = 'plain'
    for m in pattern.finditer(preamble):
        if m.group('style') is not None:
            style = m.group('style').strip()
            continue
        name = m.group('name').strip()
        title = m.group('title').strip()
        semantic = _THEOREM_KIND_FROM_TITLE.get(title)
        if not semantic:
            key = title.lower()
            semantic = next((x for x in ('theorem','definition','proposition','lemma','corollary',
                                         'example','remark','question','notation','conjecture')
                             if x in key), 'custom')
        declared[name] = (semantic, title, style in custom_normal_styles or style == 'definition')

    # Existing handwritten wrappers such as
    # \newenvironment{thm}{\begin{leftbar}\begin{theo}}{\end{theo}\end{leftbar}}
    # can be emitted by Pandoc either as .thm or as .theo.
    def braced_arg(text: str, pos: int) -> tuple[str,int] | None:
        while pos < len(text) and text[pos].isspace(): pos += 1
        if pos >= len(text) or text[pos] != '{': return None
        start=pos+1; depth=1; pos+=1
        while pos<len(text):
            if text[pos]=='{' and (pos==0 or text[pos-1]!='\\'): depth+=1
            elif text[pos]=='}' and (pos==0 or text[pos-1]!='\\'):
                depth-=1
                if depth==0: return (text[start:pos],pos+1)
            pos+=1
        return None
    wrappers: dict[str, str] = {}
    for m in re.finditer(r'\\(?:re)?newenvironment\*?', preamble):
        first=braced_arg(preamble,m.end())
        if not first: continue
        name, pos=first
        # Optional argument count/default is not needed for environment mapping.
        while pos<len(preamble) and preamble[pos].isspace(): pos+=1
        while pos<len(preamble) and preamble[pos]=='[':
            close=preamble.find(']',pos+1)
            if close<0: break
            pos=close+1
            while pos<len(preamble) and preamble[pos].isspace(): pos+=1
        body=braced_arg(preamble,pos)
        if not body: continue
        refs=re.findall(r'\\begin\s*\{([^{}]+)\}',body[0])
        if refs: wrappers[name.strip()]=refs[-1]
    for _ in range(5):
        for alias, target in wrappers.items():
            if alias not in declared and target in declared:
                declared[alias]=declared[target]
    return declared



# Static numbering model for amsthm/LaTeX counters.  Pandoc deliberately does
# not implement LaTeX's counter reset/representation rules: its HTML theorem
# headers tend to be flat (Theorem 1, Proposition 2, ...).  Do not run TeX to
# infer counters, since the input may not be trusted and LaTeX may be absent.
_SECTION_COUNTER_NAMES = ('section', 'subsection', 'subsubsection', 'paragraph', 'subparagraph')
_COUNTER_RELATIONSHIP = re.compile(
    r'\\(?P<command>numberwithin|counterwithin|counterwithout)'
    r'(?P<star>\*)?\s*\{(?P<counter>[A-Za-z@][A-Za-z@0-9]*)\}'
    r'\s*\{(?P<parent>[A-Za-z@][A-Za-z@0-9]*)\}')
_NEW_THEOREM_COUNTER = re.compile(
    r'\\newtheorem(?P<star>\*)?\s*\{(?P<name>[^{}]+)\}'
    r'\s*(?:\[(?P<shared>[^\]]+)\]\s*)?\{(?P<title>[^{}]+)\}'
    r'\s*(?:\[(?P<within>[^\]]+)\])?')


def discover_counter_relationships(source: str) -> dict[str, tuple[str | None, bool]]:
    r"""Counter -> (reset parent, prefix parent in printed counter).

    \counterwithin* is reset-only; \counterwithin and \numberwithin both
    reset and redefine the printed counter. \counterwithout removes the reset
    relationship; an existing custom \thecounter format must be read from .aux.
    """
    relationships: dict[str, tuple[str | None, bool]] = {}
    for match in _COUNTER_RELATIONSHIP.finditer(active_reference_preamble(source)):
        name = match.group('counter')
        if match.group('command') == 'counterwithout':
            relationships[name] = (None, False)
        else:
            relationships[name] = (match.group('parent'), not bool(match.group('star')))
    return relationships


def discover_theorem_counters(source: str) -> dict[str, dict[str, object]]:
    """Read \newtheorem forms and their shared/reset counter relationships.

    Maps the environment to root counter, reset counter, printed-prefix flag,
    and starred status; wrapper aliases declared with \newenvironment inherit
    their target's counter. Unknown TeX macros are not evaluated.
    """
    preamble = active_reference_preamble(source)
    raw: dict[str, tuple[str | None, str | None, bool]] = {}
    for match in _NEW_THEOREM_COUNTER.finditer(preamble):
        env = match.group('name').strip()
        raw[env] = (match.group('shared').strip() if match.group('shared') else None,
                    match.group('within').strip() if match.group('within') else None,
                    bool(match.group('star')))
    aliases: dict[str, str] = {}
    for match in re.finditer(r'\\(?:re)?newenvironment\*?\s*\{([^{}]+)\}', preamble):
        pos = match.end()
        # Skip the optional parameter count and default before the opening body.
        for _ in range(2):
            while pos < len(preamble) and preamble[pos].isspace(): pos += 1
            if pos < len(preamble) and preamble[pos] == '[':
                end = _parse_balanced_region(preamble, pos, '[', ']')
                if end is None: break
                pos = end
        while pos < len(preamble) and preamble[pos].isspace(): pos += 1
        if pos >= len(preamble) or preamble[pos] != '{': continue
        end = _parse_balanced_region(preamble, pos, '{', '}')
        if end is None: continue
        starts = re.findall(r'\\begin\s*\{([^{}]+)\}', preamble[pos:end])
        if starts: aliases[match.group(1).strip()] = starts[-1]

    relationships = discover_counter_relationships(source)
    result: dict[str, dict[str, object]] = {}
    def resolve(env: str, visiting: frozenset[str] = frozenset()) -> dict[str, object] | None:
        if env in result: return result[env]
        if env in visiting: return None
        if env not in raw:
            target = aliases.get(env)
            if target:
                inherited = resolve(target, visiting | {env})
                if inherited is not None:
                    result[env] = dict(inherited)
                    return result[env]
            return None
        shared, within, starred = raw[env]
        if starred:
            result[env] = {'root': None, 'within': None, 'prefix': False, 'starred': True}
            return result[env]
        if shared:
            base = resolve(shared, visiting | {env})
            root = base['root'] if base and base['root'] else shared
            inherited_within = base['within'] if base else None
            inherited_prefix = base['prefix'] if base else False
        else:
            root, inherited_within, inherited_prefix = env, None, False
        if root in relationships:
            inherited_within, inherited_prefix = relationships[root]
        elif not shared and within:
            inherited_within, inherited_prefix = within, True
        result[env] = {'root': root, 'within': inherited_within,
                       'prefix': inherited_prefix, 'starred': False}
        return result[env]
    for name in [*raw, *aliases]: resolve(name)
    return result


def _replace_theorem_number(div, number: str | None) -> None:
    """Change only the leading strong heading, preserving optional titles/body."""
    first = div.find('p', recursive=False)
    if first is None:
        return
    strong = first.find('strong', recursive=False)
    if strong is None:
        return
    heading = div.get('data-theorem-heading', '')
    if not heading:
        heading = re.sub(r'\s+[0-9A-Za-z]+(?:[.\-][0-9A-Za-z]+)*\s*$', '',
                         strong.get_text(' ', strip=True)).strip(' .:')
    if heading:
        strong.string = heading + (' ' + number if number is not None else '')


def number_theorems_from_structure(soup: BeautifulSoup,
                                   specs: dict[str, dict[str, object]]) -> int:
    """Assign HTML theorem numbers in document order, including unlabeled ones.

    A fresh .aux will be applied *after* this fallback, overriding a label's
    number when the author's exact TeX counter formatting is more elaborate.
    """
    active_sections: dict[str, str] = {}
    values: dict[str, int] = {}
    last_parent: dict[str, str] = {}
    numbered = 0
    for tag in soup.find_all(['section', 'div']):
        if tag.name == 'section':
            level = next((i for i in range(1, 7) if 'level'+str(i) in tag.get('class', [])), None)
            if level is not None:
                num = tag.get('data-blackboard-section-number', '')
                if num:
                    name = _SECTION_COUNTER_NAMES[level - 1] if level <= 5 else None
                    if name:
                        active_sections[name] = num
                        for later in _SECTION_COUNTER_NAMES[level:]:
                            active_sections.pop(later, None)
            continue
        if 'blackboard-theorem' not in tag.get('class', []):
            continue
        env = tag.get('data-theorem-environment', '')
        spec = specs.get(env)
        if not spec:
            continue
        if spec['starred']:
            tag['data-blackboard-theorem-starred'] = 'true'
            tag.attrs.pop('data-blackboard-theorem-number', None)
            _replace_theorem_number(tag, None)
            continue
        root = str(spec['root'])
        parent = str(spec['within']) if spec['within'] else ''
        if parent and parent not in active_sections and parent in _SECTION_COUNTER_NAMES:
            # LaTeX prints 2.0 for an unstepped subsection under section 2,
            # not simply 0; similarly 2.0.0 for subsubsection.
            depth = _SECTION_COUNTER_NAMES.index(parent)
            known = next((i for i in range(depth-1, -1, -1)
                          if _SECTION_COUNTER_NAMES[i] in active_sections), None)
            if known is None:
                parent_value = '.'.join('0' for _ in range(depth+1))
            else:
                ancestor = active_sections[_SECTION_COUNTER_NAMES[known]]
                parent_value = ancestor + '.0' * (depth-known)
        else:
            parent_value = active_sections.get(parent, '0') if parent else ''
        if parent and last_parent.get(root) != parent_value:
            values[root] = 0
            last_parent[root] = parent_value
        values[root] = values.get(root, 0) + 1
        number = (parent_value + '.' if parent and spec['prefix'] else '') + str(values[root])
        tag['data-blackboard-theorem-number'] = number
        tag['data-blackboard-theorem-root'] = root
        _replace_theorem_number(tag, number)
        numbered += 1
    return numbered


def decorate_custom_theorems(soup: BeautifulSoup, envs: dict[str, tuple[str,str,bool]]) -> int:
    """Preserve Pandoc's theorem content/labels and add semantic HTML styling."""
    count=0
    for div in soup.find_all('div'):
        name=next((name for name in div.get('class',[]) if name in envs),None)
        if not name: continue
        kind, heading, normal_body=envs[name]
        classes=list(div.get('class',[]))
        if 'blackboard-theorem' not in classes: classes.append('blackboard-theorem')
        if kind != 'custom' and kind not in classes: classes.append(kind)
        if normal_body and 'theorem-normal-body' not in classes: classes.append('theorem-normal-body')
        div['class']=classes
        div['data-theorem-kind']=kind
        div['data-theorem-heading']=heading
        div['data-theorem-environment']=name
        # Pandoc doesn't always supply an unnumbered heading for starred aliases.
        first=div.find('p',recursive=False)
        # Keep the LaTeX declaration's printed name, not the UI locale or a
        # stale name synthesized by Pandoc after encountering dormant macros.
        printed = first.find('strong', recursive=False) if first else None
        if printed:
            actual = printed.get_text(' ', strip=True)
            number = re.search(r'(?<!\d)\d+(?:\.\d+)*', actual)
            name_part = actual[:number.start()].strip(' .:') if number else actual.strip(' .:')
            if name_part and name_part != heading:
                printed.string = heading + (' ' + number.group(0) if number else '')
        if first and not printed:
            prefix=soup.new_tag('strong');prefix['class']=['theorem-generated-head']
            prefix.string=heading
            first.insert(0,prefix)
            prefix.insert_after(' ')
        count+=1
    return count


def replace_extensions(source: str) -> tuple[str, dict[str, tuple[str,str]], dict[str, tuple[str,str]], dict[str, tuple[str,str,str]]]:
    events: dict[str, tuple[str,str]] = {}
    folds: dict[str, tuple[str,str]] = {}
    pinboxes: dict[str, tuple[str,str,str]] = {}

    def replace_pin(m: re.Match[str]) -> str:
        token = f'BLACKBOARDPINEVENT{len(events):05d}END'
        events[token] = (m.group(1), m.group(2).strip())
        return f'\n\n{token}\n\n'

    def replace_open(m: re.Match[str]) -> str:
        token = f'BLACKBOARDFOLDMARK{len(folds):05d}END'
        folds[token] = ('begin', m.group(1) or '詳細')
        return f'\n\n{token}\n\n'

    def replace_close(m: re.Match[str]) -> str:
        token = f'BLACKBOARDFOLDMARK{len(folds):05d}END'
        folds[token] = ('end', '')
        return f'\n\n{token}\n\n'

    def replace_pinbox_begin(m: re.Match[str]) -> str:
        token = f'BLACKBOARDPINBOXMARK{len(pinboxes):05d}END'
        title = (m.group(1) or '固定メモ').strip() or '固定メモ'
        label = (m.group(2) or m.group(3) or '').strip()
        pinboxes[token] = ('begin', title, label)
        return f'\n\n{token}\n\n'

    def replace_pinbox_end(m: re.Match[str]) -> str:
        token = f'BLACKBOARDPINBOXMARK{len(pinboxes):05d}END'
        pinboxes[token] = ('end', '', '')
        return f'\n\n{token}\n\n'

    # pinbox is a block-level authoring environment; accept a label directly
    # after \begin on the same or the following line. The original TeX is untouched.
    source = re.sub(
        r'(?m)^[ \t]*\\begin\{pinbox\}(?:\[([^]\n]*)\])?[ \t]*'
        r'(?:\\label\{([^{}\n]+)\})?[ \t]*'
        r'(?:\n[ \t]*\\label\{([^{}\n]+)\}[ \t]*)?(?=\n|$)',
        replace_pinbox_begin, source)
    source = re.sub(r'(?m)^[ \t]*\\end\{pinbox\}[ \t]*$', replace_pinbox_end, source)

    source = re.sub(r'(?m)^\s*\\(pin|unpin)\{([^{}\n]+)\}[ \t]*$', replace_pin, source)
    # Custom \\begin{details}[title] / \\end{details} must occupy whole lines.
    source = re.sub(r'(?m)^\s*\\begin\{details\}(?:\[([^\]\n]*)\])?[ \t]*$', replace_open, source)
    source = re.sub(r'(?m)^\s*\\end\{details\}[ \t]*$', replace_close, source)
    return source, events, folds, pinboxes



# The LaTeX reader does not execute arbitrary .sty files.  We deliberately
# support a bounded, non-executing subset of declarations from .sty files in
# the same project, instead of invoking LaTeX to expand untrusted packages.
_PACKAGE_DECL = re.compile(r'\\(?:usepackage|RequirePackage)(?:\s*\[[^\]]*\])?\s*\{([^{}]+)\}')
_SIMPLE_CMD_HEAD = re.compile(
    r'\\(?:newcommand|renewcommand|providecommand)\*?\s*'
    r'(?:\{\\[A-Za-z@]+\}|\\[A-Za-z@]+)\s*'
    r'(?:\[\d+\]\s*)?(?:\[[^\]\n]*\]\s*)?\{')
_MATH_OPERATOR_DECL = re.compile(
    r'\\DeclareMathOperator(\*)?\s*\{(\\[A-Za-z@]+)\}\s*\{')


def _end_brace(text: str, initial: int) -> int | None:
    """End of the balanced argument after a literal opening brace."""
    depth = 1
    j = initial
    while j < len(text):
        if text[j] == '{':
            depth += 1
        elif text[j] == '}':
            depth -= 1
            if not depth:
                return j + 1
        j += 1
    return None


def _comment_mask(source: str) -> str:
    """Mask TeX comments without changing character positions."""
    lines = []
    for line in source.splitlines(keepends=True):
        cut = len(line)
        for i, c in enumerate(line):
            if c == '%' and len(line[:i]) - len(line[:i].rstrip('\\')) & 1 == 0:
                cut = i
                break
        lines.append(line[:cut] + ''.join('\n' if c == '\n' else ' ' for c in line[cut:]))
    return ''.join(lines)


def _sty_macro_declarations(sty: str) -> tuple[str, int]:
    """Only extract static command definitions; never execute package code."""
    sty = _comment_mask(sty)
    found = []
    for match in _SIMPLE_CMD_HEAD.finditer(sty):
        end = _end_brace(sty, match.end())
        if end is not None:
            found.append((match.start(), match.group() + sty[match.end():end]))
    for match in _MATH_OPERATOR_DECL.finditer(sty):
        end = _end_brace(sty, match.end())
        if end is not None:
            raw_name = match.group(2)
            body = sty[match.end():end - 1]
            variant = r'\operatorname*' if match.group(1) else r'\operatorname'
            found.append((match.start(), '\\newcommand{' + raw_name + '}{' + variant + '{' + body + '}}'))
    # The same narrow static approach also reads theorem/counter declarations
    # from a local author .sty.  Otherwise Pandoc cannot know a theorem's
    # shared counter when its declaration is not in the main .tex preamble.
    # Use the live (uncommented) package text, never execute the package.
    active = active_reference_preamble(sty)
    extra_patterns = (
        _NEW_THEOREM_COUNTER,
        _COUNTER_RELATIONSHIP,
        re.compile(r'\\theoremstyle\s*\{[^{}]+\}'),
        re.compile(r'\\(?:crefname|Crefname)\s*\{[^{}]+\}\s*\{[^{}]+\}\s*\{[^{}]+\}'),
    )
    for pattern in extra_patterns:
        for match in pattern.finditer(active):
            found.append((match.start(), match.group(0)))
    found.sort(key=lambda x: x[0])
    return '\n'.join(item for _, item in found), len(found)


def import_local_style_macros(source: str, input_tex: Path,
                              project_root: Path | None = None) -> tuple[str, set[Path]]:
    """Read only explicitly named local .sty files; reuse simple math macros.

    Installed TeX Live packages are handled by LaTeX when rendering TikZ, but
    Pandoc cannot execute arbitrary package implementations.  This helper
    intentionally does not crawl system TeX trees or follow escaping symlinks.
    """
    preamble = source.split(r'\begin{document}', 1)[0]
    local_files = set()
    additions = []
    base = input_tex.parent.resolve()
    for matched in _PACKAGE_DECL.finditer(_comment_mask(preamble)):
        for package in matched.group(1).split(','):
            package = package.strip()
            if not re.fullmatch(r'[A-Za-z0-9_./-]+', package):
                continue
            candidate = (base / (package + '.sty')).resolve()
            # Package must be inside the same author-controlled folder tree.
            if not candidate.is_relative_to(base):
                continue
            ensure_within_project(candidate, project_root)
            if not candidate.is_file() or candidate in local_files:
                continue
            local_files.add(candidate)
            package_text = candidate.read_text(encoding='utf-8-sig')
            definitions, count = _sty_macro_declarations(package_text)
            # Do not turn ordinary package implementations (notably natbib.sty)
            # into hundreds of TeX macro declarations in Pandoc.
            complex_package = (count > 40 or len(package_text) > 32000 or
                               package.lower() in {'natbib','biblatex','hyperref','cleveref',
                                                   'amsmath','amsthm','tikz','tikz-cd'} or
                               ('\\DeclareOption' in package_text and count > 10))
            if complex_package:
                print(f'ローカルパッケージ {candidate.name}: 複雑な実装のためHTML用の静的展開を省略します。',
                      file=sys.stderr)
            elif definitions:
                print(f'ローカルパッケージ: {candidate.name}（静的マクロ定義 {count} 件）', flush=True)
                additions.append(definitions)
            else:
                print(f'注意: {candidate.name}の複雑なパッケージ処理はHTMLには反映されません。',file=sys.stderr)
    if local_files:
        local_names = {path.stem for path in local_files}
        def drop_local_package(match: re.Match[str]) -> str:
            pkgs = [name.strip() for name in match.group(1).split(',')]
            kept = [name for name in pkgs if name not in local_names]
            if not kept:
                return ''
            return match.group(0).replace(match.group(1), ','.join(kept))
        source = _PACKAGE_DECL.sub(drop_local_package, source)
    if additions:
        source = source.replace(r'\begin{document}',
                                '\n' + '\n'.join(additions) + '\n' + r'\begin{document}', 1)
    return source, local_files


_STARRED_MATH_PATTERN = re.compile(
    r'\\begin\{(?P<env>equation\*|align\*|gather\*?|multline\*?|flalign\*?|alignat\*?)\}[\s\S]*?\\end\{(?P=env)\}')


def protect_starred_math(source: str) -> tuple[str, dict[str, tuple[str, str]]]:
    """Keep standalone math environments independent of surrounding paragraphs."""
    masked = _comment_mask(source)
    document_start = masked.find(r'\begin{document}')
    protected: dict[str, tuple[str, str]] = {}
    pieces = []
    prior = 0
    for match in _STARRED_MATH_PATTERN.finditer(masked):
        if match.start() <= document_start:
            continue
        env = match.group('env')
        token = f'BLACKBOARDMATHBLOCK{len(protected):05d}END'
        protected[token] = (env, source[match.start():match.end()])
        pieces.append(source[prior:match.start()])
        pieces.append('\n\n' + token + '\n\n')
        prior = match.end()
    if not protected:
        return source, protected
    pieces.append(source[prior:])
    return ''.join(pieces), protected



# Pandoc does not promise to place a literal placeholder in <p>. It can also
# occur directly in a proof/list/section container or nested inside inline
# formatting. Restore the block at the original position without requiring
# any particular Pandoc wrapper and without nesting a <div> inside <p>/<span>.
_MATH_BLOCK_CONTAINERS = frozenset({
    '[document]', 'html', 'body', 'main', 'article', 'section', 'div',
    'li', 'dd', 'dt', 'blockquote', 'aside', 'figure', 'figcaption',
    'td', 'th', 'details', 'form', 'header', 'footer',
})


def insert_math_block_at_token(soup: BeautifulSoup, text_node, token: str, box) -> None:
    """Replace a text token by a block, lifting it out of inline parents.

    Surrounding text and nested markup remain in their original order. For
    example, <p><em>before TOKEN after</em></p> becomes two paragraphs and
    the intervening math block; direct children of <li>/<div> are supported.
    """
    value = str(text_node)
    if value.count(token) != 1:
        raise ValueError(f'数式の目印が一つに定まりません: {token}')
    left, right = value.split(token, 1)
    marker = soup.new_tag('span', attrs={'data-blackboard-math-marker': token})
    if left:
        text_node.insert_before(left)
    text_node.insert_before(marker)
    if right:
        text_node.insert_after(right)
    text_node.extract()

    def has_content(tag) -> bool:
        return any((not isinstance(child, str)) or str(child).strip()
                   for child in tag.contents)

    while marker.parent is not None and marker.parent.name not in _MATH_BLOCK_CONTAINERS:
        parent = marker.parent
        before_tag = soup.new_tag(parent.name, attrs=dict(parent.attrs))
        after_tag = soup.new_tag(parent.name, attrs=dict(parent.attrs))
        seen = False
        for child in list(parent.contents):
            if child is marker:
                seen = True
            elif not seen:
                before_tag.append(child.extract())
            else:
                after_tag.append(child.extract())
        have_before = has_content(before_tag)
        if have_before:
            parent.insert_before(before_tag)
        else:
            before_tag.decompose()
        parent.insert_before(marker.extract())
        if has_content(after_tag):
            # Do not create a duplicate anchor when splitting an element.
            if have_before and 'id' in after_tag.attrs:
                del after_tag['id']
            parent.insert_before(after_tag)
        else:
            after_tag.decompose()
        parent.decompose()

    marker.replace_with(box)


def restore_starred_math(soup: BeautifulSoup, protected: dict[str, tuple[str, str]],
                         preamble: str) -> int:
    """Restore starred display math without losing any formula.

    Pandoc may emit MathML *or* an unconverted TeX span. Count both. If a
    combined batch changes the number of math blocks, reparse every item
    separately. Formulas that Pandoc cannot interpret are left as explicit
    TeX fallbacks to be rendered by bundled MathJax in the browser.
    """
    if not protected:
        return 0

    pandoc_cmd = [pandoc_executable(), '-f', 'latex', '-t', 'html', detect_pandoc_math_option()]

    def render_blocks(items: list[str]) -> tuple[list, str]:
        render_source = (preamble + '\n' + r'\begin{document}' + '\n' +
                         '\n\n'.join(items) + '\n' + r'\end{document}')
        result = subprocess.run(
            pandoc_cmd, input=normalize_pandoc_math(render_source), text=True,
            encoding='utf-8', capture_output=True)
        if result.returncode:
            raise RuntimeError('display mathのPandoc処理に失敗しました:\n' + result.stderr)
        parsed = BeautifulSoup(result.stdout, 'html.parser')
        candidates = parsed.select('math[display="block"], span.math.display')
        return candidates, result.stderr

    raws = [raw for _, raw in protected.values()]
    candidates, warnings = render_blocks(raws)
    if len(candidates) != len(protected):
        print('注意: display math の一括変換でブロック数が一致しなかったため、'
              f'{len(protected)} 件を個別に再解析します（一括出力 {len(candidates)} 件）。',
              file=sys.stderr)
        candidates = []
        for idx, raw in enumerate(raws, 1):
            blocks, stderr = render_blocks([raw])
            if len(blocks) == 1:
                candidates.append(blocks[0])
            else:
                print(f'注意: 数式 {idx} はMathMLに変換できませんでした。'
                      'HTMLではMathJaxでの描画を試みます。', file=sys.stderr)
                candidates.append(None)

    fallback_count = 0
    for (token, (env, raw)), candidate in zip(protected.items(), candidates):
        matches = [node for node in soup.find_all(string=True) if token in str(node)]
        if len(matches) != 1:
            raise RuntimeError(f'数式環境の挿入位置を確認できません: {env} ({token})')
        text = matches[0]
        box = soup.new_tag('div', attrs={'class': 'blackboard-math-block',
                                        'data-math-environment': env})
        if candidate is not None and candidate.name == 'math':
            rendered = BeautifulSoup(str(candidate), 'html.parser')
            box.append(rendered.math)
        else:
            fallback_count += 1
            # Preserve the exact original source. MathJax will attempt
            # rendering, and on failure this TeX remains visible and copyable.
            fallback = soup.new_tag('pre', attrs={'class': 'blackboard-math-fallback',
                                                  'data-display-tex': 'true'})
            fallback.string = raw
            box.append(fallback)
        insert_math_block_at_token(soup, text, token, box)
    if fallback_count:
        print(f'警告: {fallback_count} 件の数式はPandocでMathML化できませんでした。'
              '元のTeXを保持し、ブラウザ内のMathJaxで表示を試みます。', file=sys.stderr)
    return len(protected)




# For ordinary inline \colorbox, do not rasterize the whole surrounding
# equation onto a white rectangle. Render the mathematical parts as MathML
# and keep the colored box as HTML with font-relative TeX-like padding.
# More complicated TeX stays on the lossless PDF-image fallback path.
_CSS_TEX_COLOR = re.compile(r'^(?:[A-Za-z]{1,24}|#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?)$')


def _colorbox_argument(source: str, start: int) -> tuple[str, int] | None:
    while start < len(source) and source[start].isspace():
        start += 1
    if start >= len(source) or source[start] != '{':
        return None
    end = _parse_balanced_region(source, start, '{', '}')
    return (source[start+1:end-1], end) if end is not None else None


def _pandoc_inline_mathml(soup: BeautifulSoup, expr: str):
    """Return detached MathML for a short math expression, or None."""
    if not expr.strip():
        return None
    try:
        proc = subprocess.run(
            [pandoc_executable(), '-f', 'latex', '-t', 'html', '--mathml'],
            input='$'+expr+'$', capture_output=True, text=True,
            encoding='utf-8', timeout=12)
        if proc.returncode != 0 or 'Could not convert' in proc.stderr:
            return None
        parsed = BeautifulSoup(proc.stdout, 'html.parser')
        math = parsed.find('math')
        if math is None:
            return None
        return BeautifulSoup(str(math), 'html.parser').math
    except (OSError, subprocess.TimeoutExpired):
        return None


def _restore_simple_inline_colorboxes(soup: BeautifulSoup, node) -> bool:
    """MathML + CSS representation of a safe subset of TeX color boxes.

    We only accept a named/hex color, balanced arguments, and TeX that Pandoc
    can turn into MathML. Unsupported contents retain their PDF fallback.
    """
    if node.get('data-display-tex') != 'false' and 'inline' not in node.get('class', []):
        return False
    expression = node.get_text().strip()
    if len(expression) >= 2 and expression.startswith('$') and expression.endswith('$'):
        expression = expression[1:-1]
    elif expression.startswith(r'\(') and expression.endswith(r'\)'):
        expression = expression[2:-2]
    if not r'\colorbox' in expression and not r'\fcolorbox' in expression:
        return False

    root = soup.new_tag('span', attrs={'class':'blackboard-colored-inline-math'})
    cursor = 0
    pattern = re.compile(r'\\(fcolorbox|colorbox)\b')
    found = 0
    for match in pattern.finditer(expression):
        if match.start() < cursor:
            continue
        before = expression[cursor:match.start()]
        if before.strip():
            rendered = _pandoc_inline_mathml(soup, before)
            if rendered is None: return False
            root.append(rendered)
        pos = match.end()
        border = None
        if match.group(1) == 'fcolorbox':
            parsed = _colorbox_argument(expression, pos)
            if parsed is None: return False
            border, pos = parsed
        parsed = _colorbox_argument(expression, pos)
        if parsed is None: return False
        background, pos = parsed
        parsed = _colorbox_argument(expression, pos)
        if parsed is None: return False
        content, pos = parsed
        if not _CSS_TEX_COLOR.fullmatch(background.strip()) or (
                border and not _CSS_TEX_COLOR.fullmatch(border.strip())):
            return False

        foreground = None
        stripped = content.strip()
        if stripped.startswith(r'\textcolor'):
            parsed = _colorbox_argument(stripped, len(r'\textcolor'))
            if parsed is None: return False
            foreground, q = parsed
            parsed = _colorbox_argument(stripped, q)
            if parsed is None or parsed[1] != len(stripped): return False
            stripped = parsed[0].strip()
            if not _CSS_TEX_COLOR.fullmatch(foreground.strip()):return False
        is_math = (len(stripped)>=2 and stripped[0] == '$' and stripped[-1] == '$')
        content_expr = stripped[1:-1] if is_math else stripped
        inner = _pandoc_inline_mathml(soup, content_expr)
        if inner is None:return False
        styles = ['background-color:'+background.strip()]
        if foreground: styles.append('color:'+foreground.strip())
        if border:styles.append('border:1px solid '+border.strip())
        colored = soup.new_tag('span', attrs={'class':'blackboard-tex-colorbox',
                                               'style':';'.join(styles)})
        colored.append(inner)
        root.append(colored)
        cursor = pos
        found += 1
    if not found:return False
    tail = expression[cursor:]
    if tail.strip():
        rendered = _pandoc_inline_mathml(soup, tail)
        if rendered is None:return False
        root.append(rendered)
    node.replace_with(root)
    return True


def render_unsupported_tabular_math(soup: BeautifulSoup, source: str, input_tex: Path,
                                    cache_dir: Path, *, engine: str = 'lualatex',
                                    fmt: str = 'png', dpi: int = 220) -> set[Path]:
    r"""Render TeX-only math (tabular, kbordermatrix, colorbox, cases) from PDF.

    Pandoc/MathJax cannot reliably reproduce text-mode color boxes inside
    mathematics. Preserve the original LaTeX as an image with sharp text.
    MathML-supported cases equations stay MathML; this is a fallback only.
    """
    needles = (r'\begin{tabular}', r'\kbordermatrix', r'\colorbox',
               r'\fcolorbox', r'\begin{cases}', r'\begin{dcases}',
               r'\begin{cases*}', r'\begin{dcases*}')
    candidates = [tag for tag in soup.select('.blackboard-math-fallback')
                  if any(command in tag.get_text() for command in needles)]
    if not candidates:
        return set()
    result: set[Path] = set()
    try:
        head, _, _ = prepare_tikz_render_context(source, engine)
    except Exception as exc:
        print(f'注意: TeX固有数式の画像化の準備に失敗: {exc}', file=sys.stderr)
        return result
    # Some text-mode constructs require varwidth. This is used only for math,
    # and never for general TikZ pictures whose labels may extend the bounds.
    head = head.replace('border=3pt', 'border=4pt,varwidth', 1)
    for node in candidates:
        if (r'\colorbox' in node.get_text() or r'\fcolorbox' in node.get_text()) and \
                _restore_simple_inline_colorboxes(soup, node):
            continue
        raw = node.get_text()
        if 'BLACKBOARDTIKZ' in raw:
            continue
        inline = node.get('data-display-tex') == 'false' or 'inline' in node.get('class', [])
        drawing_raw = raw.strip()
        # Only standalone cases fallback gets a math-mode wrapper.
        if drawing_raw.startswith((r'\begin{cases}', r'\begin{dcases}',
                                   r'\begin{cases*}', r'\begin{dcases*}')):
            drawing_raw = r'\[' + drawing_raw + r'\]'
        if r'\kbordermatrix{' in drawing_raw:
            needle = r'\kbordermatrix{'
            offset = 0
            while (begin := drawing_raw.find(needle, offset)) >= 0:
                open_pos = begin + len(needle)-1
                end_pos = _parse_balanced_region(drawing_raw,open_pos,'{','}')
                if not end_pos:break
                original = drawing_raw[begin:end_pos]
                replacement = r'\hbox{' + original + '}'
                drawing_raw = drawing_raw[:begin] + replacement + drawing_raw[end_pos:]
                offset = begin + len(replacement)
        try:
            path = render_standalone_fragment(
                drawing_raw, head, cache_dir, engine=engine, fmt=fmt,
                dpi=max(dpi,600) if fmt=='png' else dpi,
                input_root=input_tex.parent,
                version_tag='blackboard-tex-only-math-v3-cases-star',
                target_width_px=((3072 if inline else 4096) if fmt=='png' else 0))
        except Exception as exc:
            print('注意: TeX固有数式のPDF画像化に失敗しました。元のTeXを保持します: '
                  + str(exc)[-850:],file=sys.stderr)
            continue
        result.add(path)
        attrs={'class':'tikz-image rendered-math-image tex-only-math-image'
                       + (' inline-fragment' if inline else ''),
               'alt':raw,'data-display-tex':str(not inline).lower()}
        img=soup.new_tag('img',src=path.as_posix(),attrs=attrs)
        if inline:
            span=soup.new_tag('span',attrs={'class':'inline-rendered-fragment math-inline-tikz'})
            span.append(img)
            node.replace_with(span)
        else:
            parent=node.parent
            if parent and parent.name=='div' and 'blackboard-math-block' in parent.get('class', []):
                parent['class']=list(dict.fromkeys([*parent.get('class', []),'rendered-math-image-block']))
            node.replace_with(img)
    return result


def isolate_block_math(soup: BeautifulSoup) -> int:
    """Do not leave display MathML inside prose paragraphs (Pandoc does)."""
    count = 0
    for node in list(soup.select('math[display="block"]')):
        if node.find_parent('div', class_='blackboard-math-block'):
            continue
        parent = node.parent
        # Split a paragraph around the display equation while preserving order.
        if parent and parent.name == 'p':
            before = soup.new_tag('p')
            after = soup.new_tag('p')
            seen = False
            for child in list(parent.contents):
                if child is node:
                    seen = True
                elif not seen:
                    before.append(child.extract())
                else:
                    after.append(child.extract())
            box = soup.new_tag('div', attrs={'class': 'blackboard-math-block'})
            box.append(node.extract())
            if before.get_text(strip=True):
                parent.insert_before(before)
            parent.insert_before(box)
            if after.get_text(strip=True):
                parent.insert_before(after)
            parent.decompose()
            count += 1
        else:
            box = soup.new_tag('div', attrs={'class': 'blackboard-math-block'})
            node.wrap(box)
            count += 1
    return count


def normalize_pandoc_math(source: str) -> str:
    r"""Normalize math *only for Pandoc*, never modify the original .tex.

    \relax is a valid TeX no-op but is rejected by Pandoc's texmath reader
    in e.g. $\mathbb{K}^E/\relax\alpha$.  Remove it only inside math spans,
    not in a preamble where \let\Im\relax can be meaningful.  Leave all other
    unknown macros intact for the offline MathJax fallback.
    """
    for stem in ('big', 'Big', 'bigg', 'Bigg'):
        source = source.replace('\\' + stem + 'l|', r'\left|')
        source = source.replace('\\' + stem + 'r|', r'\right|')

    def strip_math_noops(match: re.Match[str]) -> str:
        return re.sub(r'\\relax(?![A-Za-z@])', '', match.group(0))

    # Preserve escaped dollars and macros that live outside math.
    math_delimiters = re.compile(
        r'(?<!\\)\$\$[\s\S]*?(?<!\\)\$\$'
        r'|(?<!\\)\$(?!\$)(?:\\.|[^$\\])*?(?<!\\)\$'
        r'|\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\]'
    )
    source = math_delimiters.sub(strip_math_noops, source)
    for env in ('equation', 'equation*', 'align', 'align*', 'gather', 'gather*',
                'multline', 'multline*', 'math', 'displaymath'):
        block = re.compile(r'\\begin\{' + re.escape(env) + r'\}[\s\S]*?\\end\{' + re.escape(env) + r'\}')
        source = block.sub(strip_math_noops, source)
    return source


# MathML's default operator dictionary enlarges these large operators by a
# browser/font-dependent factor.  At lecture-size text that can be excessive.
_MATHML_LARGE_OPERATORS = frozenset('∑∏∐⋃⋂⋁⋀⨁⨂⨀⨄⨆')


def normalize_mathml_large_operators(soup: BeautifulSoup) -> int:
    """Keep the symbols and limits intact but turn off browser auto-enlargement."""
    count = 0
    for mo in soup.select('math mo'):
        if mo.get_text(strip=True) in _MATHML_LARGE_OPERATORS:
            mo['largeop'] = 'false'
            mo['data-blackboard-large-operator'] = 'true'
            count += 1
    return count


def find_external_tool(name: str, env_override: str = '') -> str | None:
    """Look for a documented executable, including standard TeX Live macOS paths.

    Do not treat shutil.which() failure as proof a TeX installation is absent:
    macOS sandbox restrictions may make os.access() report a false negative.
    """
    options: list[str] = []
    override = os.environ.get(env_override, '') if env_override else ''
    if override:
        options.append(override)
    if sys.platform == 'darwin':
        options.extend([
            '/Library/TeX/texbin/' + name,
            '/usr/local/bin/' + name,
            '/opt/homebrew/bin/' + name,
            '/opt/local/bin/' + name,
            '/usr/bin/' + name,
        ])
    found = shutil.which(name)
    if found:
        options.append(found)
    for candidate in dict.fromkeys(options):
        if candidate and Path(candidate).is_file():
            # Path.is_file follows symlinks. Subprocess will reveal exec denial.
            return candidate
    return None


def find_tex_engine(name: str) -> str:
    configured = os.environ.get('BLACKBOARD_LATEX', '') if name == 'lualatex' else ''
    if configured and Path(configured).is_file():
        return configured
    target = find_external_tool(name)
    if target:
        return target
    raise RuntimeError(
        f'TikZの描画用{name}が見つかりません。'
        'MacTeXを導入済みの場合、/Library/TeX/texbin/' + name + ' を確認してください。'
        'App Sandboxからの実行許可の問題である可能性もあります。'
    )


# If a converter is installed but fails at runtime (for example dvisvgm
# without a working PDF backend), avoid attempting it for every figure.
_FAILED_SVG_CONVERTERS: set[str] = set()


def choose_image_export(fmt: str) -> tuple[str, str]:
    if fmt == 'png':
        quartz = os.environ.get('BLACKBOARD_PDF_RENDERER', '')
        if quartz and Path(quartz).is_file():
            return ('quartz', quartz)
        poppler = find_external_tool('pdftocairo', 'BLACKBOARD_PDFTOCAIRO')
        if poppler:
            return ('pdftocairo', poppler)
        if sys.platform == 'darwin' and Path('/usr/bin/sips').is_file():
            return ('sips', '/usr/bin/sips')
        raise RuntimeError('PNG生成にはpdftocairo（Poppler）が必要です。macOSでは標準のsipsも利用できます。')
    if fmt != 'svg':
        raise ValueError(f'未対応の画像形式: {fmt}')
    converter = find_external_tool('pdf2svg')
    if converter and converter not in _FAILED_SVG_CONVERTERS:
        return ('pdf2svg', converter)
    # MacTeX / TeX Live normally ships dvisvgm. Preserve font glyph outlines
    # as SVG paths so the standalone HTML stays self-contained and crisp.
    converter = find_external_tool('dvisvgm', 'BLACKBOARD_DVISVGM')
    if converter and converter not in _FAILED_SVG_CONVERTERS:
        try:
            probe = subprocess.run([converter, '--version'], capture_output=True,
                                   text=True, timeout=8)
            if probe.returncode == 0:
                return ('dvisvgm', converter)
        except (OSError, subprocess.TimeoutExpired):
            pass
    # Poppler also supports -svg. This is often already installed for PNG
    # and avoids unnecessarily requiring pdf2svg or Inkscape.
    converter = find_external_tool('pdftocairo', 'BLACKBOARD_PDFTOCAIRO')
    if converter and converter not in _FAILED_SVG_CONVERTERS:
        try:
            help_output = subprocess.run([converter, '-h'], capture_output=True,
                                         text=True, timeout=8)
            if re.search(r'(?m)^\s*-svg\b', help_output.stdout+'\n'+help_output.stderr):
                return ('pdftocairo-svg', converter)
        except (OSError, subprocess.TimeoutExpired):
            pass
    converter = find_external_tool('inkscape')
    if converter and converter not in _FAILED_SVG_CONVERTERS:
        return ('inkscape', converter)
    raise RuntimeError('SVG描画ツールが見つかりません')


def resolve_image_format(fmt: str) -> str:
    """Choose an actual format once for the entire conversion.

    If SVG was explicitly selected but is unavailable, use the existing
    offline PNG renderer (signed CoreGraphics in the Mac app, or Poppler).
    This keeps cache extensions, embedded MIME types and renderers consistent.
    """
    if fmt != 'svg':
        return fmt
    try:
        choose_image_export('svg')
        return 'svg'
    except RuntimeError:
        png_kind, _ = choose_image_export('png')
        print('注意: SVG出力に必要なツールがないためPNGへ自動切替します。'
              f' PDF描画: {png_kind}。低解像度のsipsを使う場合は画質に制限があります。',
              flush=True)
        return 'png'



# PDF-mode LuaLaTeX must not inherit driver options intended for
# (u)pLaTeX -> DVI -> dvipdfmx.  Only the *generated TikZ job* is modified.
_DVI_PDF_DRIVER_OPTIONS = frozenset({
    'dvipdfmx', 'dvipdfm', 'dvips', 'dviwindo', 'hypertex',
    'vtex', 'textures', 'ps2pdf', 'xdvipdfmx', 'pdftex',
})


def normalize_tikz_pdf_preamble(preamble: str, engine: str) -> tuple[str, int]:
    """Remove incompatible explicit driver options in a temporary TikZ preamble.

    This does not change the user's document and keeps other package options,
    package names, macro definitions, and TikZ libraries intact.  When xelatex
    is selected, its driver negotiation is left alone.
    """
    if engine not in ('lualatex', 'pdflatex'):
        return preamble, 0

    count = 0
    def clean_options(raw: str) -> str:
        nonlocal count
        kept = []
        for option in raw.split(','):
            normalized = option.strip().lower().replace(' ', '')
            if normalized in _DVI_PDF_DRIVER_OPTIONS or (
                normalized.startswith('driver=')
                and normalized[len('driver='):] in _DVI_PDF_DRIVER_OPTIONS
            ):
                count += 1
            else:
                kept.append(option)
        return ','.join(kept).strip()

    # E.g. \usepackage[dvipdfmx,unicode]{hyperref}; preserve `unicode`.
    pkg = re.compile(r'\\(?P<cmd>usepackage|RequirePackage)\s*\[(?P<options>[^\]]*)\]\s*\{(?P<packages>[^{}]+)\}')
    def replace_package(m: re.Match[str]) -> str:
        options = clean_options(m.group('options'))
        if options:
            return '\\' + m.group('cmd') + '[' + options + ']{' + m.group('packages') + '}'
        return '\\' + m.group('cmd') + '{' + m.group('packages') + '}'
    preamble = pkg.sub(replace_package, preamble)

    # Options may be passed before the package declaration.
    pass_options = re.compile(r'\\PassOptionsToPackage\s*\{(?P<options>[^{}]*)\}\s*\{(?P<packages>[^{}]+)\}')
    def replace_pass(m: re.Match[str]) -> str:
        options = clean_options(m.group('options'))
        if options:
            return '\\PassOptionsToPackage{' + options + '}{' + m.group('packages') + '}'
        return ''
    preamble = pass_options.sub(replace_pass, preamble)
    return preamble, count

# The original document may use (u)pLaTeX -> dvipdfmx for PDF output.
# pxjahyper needs the pLaTeX2e format and must not be carried into the
# temporary LuaLaTeX/standalone document used solely to rasterize TikZ.
# Keep all other packages, including hyperref and tikz libraries.
_TIKZ_PLATEX_ONLY_PACKAGES = frozenset({'pxjahyper'})


def omit_tikz_platex_only_packages(preamble: str, engine: str) -> tuple[str, int]:
    """Omit pLaTeX-only packages in transient TikZ jobs (never in user TeX).

    Also handles comma-separated package lists and PassOptionsToPackage.
    This is deliberately a narrow compatibility rule: other potentially
    incompatible packages should be reported rather than silently dropped.
    """
    if engine != 'lualatex':
        return preamble, 0

    removed = 0
    package_pattern = re.compile(
        r'\\(?P<cmd>usepackage|RequirePackage)\s*'
        r'(?:\[(?P<options>[^\]]*)\]\s*)?'
        r'\{(?P<packages>[^{}]+)\}',
    )

    def replace_packages(match: re.Match[str]) -> str:
        nonlocal removed
        pkgs = [p.strip() for p in match.group('packages').split(',')]
        keep = [p for p in pkgs if p.lower() not in _TIKZ_PLATEX_ONLY_PACKAGES]
        if len(keep) == len(pkgs):
            return match.group(0)
        removed += len(pkgs) - len(keep)
        if not keep:
            return ''
        options = match.group('options')
        opts = '[' + options + ']' if options is not None else ''
        return '\\' + match.group('cmd') + opts + '{' + ','.join(keep) + '}'

    preamble = package_pattern.sub(replace_packages, preamble)

    passed_options = re.compile(
        r'\\PassOptionsToPackage\s*\{(?P<options>[^{}]*)\}\s*'
        r'\{(?P<package>[^{}]+)\}',
    )

    def replace_passed_options(match: re.Match[str]) -> str:
        nonlocal removed
        if match.group('package').strip().lower() in _TIKZ_PLATEX_ONLY_PACKAGES:
            removed += 1
            return ''
        return match.group(0)

    return passed_options.sub(replace_passed_options, preamble), removed


def _parse_balanced_region(text: str, start: int, opener: str, closer: str) -> int | None:
    """Return the position just after a balanced region starting at *start*."""
    if start >= len(text) or text[start] != opener:
        return None
    depth = 1
    pos = start + 1
    while pos < len(text):
        if text[pos] == opener and (pos == 0 or text[pos-1] != '\\'):
            depth += 1
        elif text[pos] == closer and (pos == 0 or text[pos-1] != '\\'):
            depth -= 1
            if depth == 0:
                return pos + 1
        pos += 1
    return None




def normalize_simple_cases_star(source: str) -> tuple[str, int]:
    r"""Render elementary mathtools cases* natively as responsive MathML.

    In cases*, the right column is TeX text mode with optional $...$ math.
    Pandoc only understands the math-mode cases environment. Rewrite that
    *conversion copy* into a cases table whose right column is alternating
    \text{...} and math pieces. Leave complex cases* untouched for PDF fallback.
    The original TeX file is never edited.
    """
    pattern = re.compile(r'\\begin\{cases\*\}([\s\S]*?)\\end\{cases\*\}')
    count = 0

    def compatible(match: re.Match[str]) -> str:
        nonlocal count
        raw = match.group(1)
        if raw.count('$') % 2:
            return match.group(0)
        # Split only on top-level row separators, preserving formulas. A
        # condition containing macro arguments or extra alignment columns is
        # intentionally left to the exact TeX PDF fallback.
        rows = re.split(r'(?<!\\)\\\\(?:\[[0-9.]+(?:pt|em|ex)\])?',raw)
        converted = []
        for row in rows:
            if '&' not in row:
                return match.group(0)
            left, right = row.split('&',1)
            right = right.strip()
            if '&' in right or not left.strip():
                return match.group(0)
            parts = right.split('$')
            if len(parts) % 2 != 1:
                return match.group(0)
            result = []
            for i, part in enumerate(parts):
                if i % 2:
                    if not part.strip() or '\\begin' in part or '\\end' in part:
                        return match.group(0)
                    result.append(part)
                elif part:
                    # Do not risk a second TeX parser on nested text macros,
                    # arbitrary braces, or unmatched escapes.
                    if any(c in part for c in '{}&\\'):
                        return match.group(0)
                    result.append(r'\text{' + part + '}')
            converted.append(left.rstrip() + ' & ' + ' '.join(result))
        count += 1
        return r'\begin{cases}'+(r' \\'+'\n').join(converted)+r'\end{cases}'
    return pattern.sub(compatible, source), count


def extract_tikz_fragments(source: str) -> tuple[str, dict[str, dict[str, str]]]:
    """Replace tikz/tikzpicture/tikzcd fragments with reversible tokens.

    This allows Pandoc to keep surrounding prose/math structure. Tokens are
    swapped back to rendered images after HTML conversion. The original TeX is
    never modified on disk.
    """
    masked = _comment_mask(source)
    document_start = masked.find(r'\begin{document}')
    if document_start < 0:
        document_start = 0
    taken: list[tuple[int, int, str, str]] = []

    env_pattern = re.compile(r'\\begin\{(?P<env>tikzpicture|tikzcd|cases\*|dcases\*)\}(?:\[[^\n]*?\])?[\s\S]*?\\end\{(?P=env)\}')
    for match in env_pattern.finditer(masked):
        if match.start() < document_start:
            continue
        taken.append((match.start(), match.end(), match.group('env'), source[match.start():match.end()]))

    def overlaps(start: int, end: int) -> bool:
        return any(not (end <= a or start >= b) for a, b, *_ in taken)

    for match in re.finditer(r'\\tikz(?![A-Za-z@])', masked[document_start:]):
        start = document_start + match.start()
        if overlaps(start, start + 5):
            continue
        pos = start + len(r'\tikz')
        while pos < len(masked) and masked[pos].isspace():
            pos += 1
        if pos < len(masked) and masked[pos] == '[':
            end_opt = _parse_balanced_region(masked, pos, '[', ']')
            if end_opt is None:
                continue
            pos = end_opt
            while pos < len(masked) and masked[pos].isspace():
                pos += 1
        if pos >= len(masked) or masked[pos] != '{':
            continue
        end_body = _parse_balanced_region(masked, pos, '{', '}')
        if end_body is None:
            continue
        taken.append((start, end_body, 'tikz', source[start:end_body]))

    if not taken:
        return source, {}
    taken.sort(key=lambda item: item[0])
    cleaned: list[tuple[int, int, str, str]] = []
    last_end = -1
    for item in taken:
        if item[0] >= last_end:
            cleaned.append(item)
            last_end = item[1]
    pieces: list[str] = []
    mapping: dict[str, dict[str, str]] = {}
    cursor = 0
    for idx, (start, end, kind, tex) in enumerate(cleaned):
        token = f'BLACKBOARDTIKZTOKEN{idx:05d}END'
        mapping[token] = {'kind': kind, 'tex': tex}
        pieces.append(source[cursor:start])
        # Preserve math delimiters: injecting paragraph breaks inside equations
        # would split the surrounding math environment.
        replacement = ' ' + token + ' '
        pieces.append(replacement)
        cursor = end
    pieces.append(source[cursor:])
    return ''.join(pieces), mapping



def clean_class_metadata_for_tikz(preamble: str) -> str:
    """Keep TeX drawing dependencies, remove journal class-only metadata.

    Operates on temporary TeX only.  These macros do not affect TikZ drawing,
    but are undefined when a journal class is replaced with standalone.
    """
    metadata_commands = ('journal','volume','number','issue','pages','firstpage','lastpage',
                         'received','revised','accepted','published','doi','arxiv','subjclass',
                         'keywords','shorttitle','shortauthor','runningtitle','runningauthor',
                         'correspondingauthor','articletype','classification','msc')
    for name in metadata_commands:
        pattern = re.compile(r'\\' + name + r'(?![a-zA-Z@])\s*\{[^{}]*\}')
        preamble = pattern.sub('', preamble)
    return preamble



# A journal preamble is not valid in a standalone drawing document.  In
# particular class-only commands such as \address, \journal, \maketitle, and
# a second \documentclass can fail long before the TikZ code is reached.
# Instead of excluding an ever-growing set of metadata commands, select
# drawing dependencies from *top-level* preamble declarations only.
_DRAWING_DECLARATION_ARGS = {
    'usepackage': 1, 'RequirePackage': 1, 'PassOptionsToPackage': 2,
    'usetikzlibrary': 1, 'usepgflibrary': 1, 'usepgfplotslibrary': 1,
    'tikzset': 1, 'pgfplotsset': 1, 'pgfkeys': 1,
    'tikzfeynmanset': 1, 'forestset': 1,
    'definecolor': 3, 'colorlet': 2,
    'newcommand': 2, 'renewcommand': 2, 'providecommand': 2,
    'DeclareRobustCommand': 2, 'DeclareMathOperator': 2,
    'DeclarePairedDelimiter': 2, 'DeclarePairedDelimiterX': 3,
    'newlength': 1, 'setlength': 2,
    'pgfmathsetmacro': 2, 'pgfmathtruncatemacro': 2,
    'pgfmathdeclarefunction': 3,
    'tdplotsetmaincoords': 2, 'tdplotsetrotatedcoords': 3,
    'tdplotsetthetaplanecoords': 1,
}
_DRAWING_DECLARATION_NO_ARGS = {'makeatletter', 'makeatother'}
_DRAWING_DEFS = {'def', 'edef', 'gdef', 'xdef'}


def drawing_preamble_declarations(preamble: str) -> str:
    """Extract only supported top-level dependencies for temporary TikZ jobs.

    Use balanced TeX arguments rather than deleting a single documentclass with
    a regex.  The original source and class-specific metadata are untouched;
    no TeX, package code, or user-provided script is executed here.
    """
    masked = _comment_mask(preamble)
    n = len(masked)
    kept = []
    cursor = 0
    depth = 0

    def consume_args(start: int, required: int) -> int | None:
        pos = start
        got = 0
        while pos < n and got < required:
            while pos < n and masked[pos].isspace():
                pos += 1
            # newcommand can use \foo rather than {\foo} as its first arg.
            if got == 0 and masked[pos:pos+1] == '\\':
                control = re.match(r'\\(?:[A-Za-z@]+|.)', masked[pos:])
                if control:
                    pos += control.end()
                    got += 1
                    continue
            # A declaration can have optional arguments before/among braces.
            if pos < n and masked[pos] == '[':
                end = _parse_balanced_region(masked, pos, '[', ']')
                if end is None:
                    return None
                pos = end
                continue
            if pos >= n or masked[pos] != '{':
                return None
            end = _parse_balanced_region(masked, pos, '{', '}')
            if end is None:
                return None
            pos = end
            got += 1
        return pos if got == required else None

    while cursor < n:
        char = masked[cursor]
        if char == '\\':
            command = re.match(r'\\([A-Za-z@]+)\*?', masked[cursor:])
            if command:
                name = command.group(1)
                start = cursor
                end_name = cursor + command.end()
                if depth == 0 and name in _DRAWING_DECLARATION_NO_ARGS:
                    kept.append(preamble[start:end_name]); cursor = end_name; continue
                if depth == 0 and name in _DRAWING_DECLARATION_ARGS:
                    end = consume_args(end_name, _DRAWING_DECLARATION_ARGS[name])
                    if end is not None:
                        kept.append(preamble[start:end]); cursor = end; continue
                if depth == 0 and name in _DRAWING_DEFS:
                    # \def\foo#1{...}; \edef/\gdef have the same shape.
                    begin = end_name
                    while begin < n and masked[begin] != '{':
                        if masked[begin] in '\\}':
                            break
                        begin += 1
                    end = _parse_balanced_region(masked, begin, '{', '}') if begin < n else None
                    if end is not None:
                        kept.append(preamble[start:end]); cursor = end; continue
                # Skip all arguments to an unknown command (journal metadata,
                # \documentclass, etc.) so nested declarations are not copied.
                if depth == 0:
                    end = end_name
                    for _ in range(16):
                        while end < n and masked[end].isspace(): end += 1
                        if end < n and masked[end] in '[{':
                            opening = masked[end]
                            next_end = _parse_balanced_region(masked, end, opening, ']' if opening == '[' else '}')
                            if next_end is None: break
                            end = next_end
                        else:
                            break
                    cursor = max(end_name, end)
                    continue
                cursor = end_name
                continue
            cursor += 2  # control symbol such as \{, \%, or \}
            continue
        if char == '{':
            depth += 1
        elif char == '}':
            depth = max(depth - 1, 0)
        cursor += 1
    return '\n'.join(kept)




def normalize_tikz_macro_declarations(preamble: str) -> tuple[str, int, int]:
    """Adapt author-defined math operators/renewals to the standalone class.

    An author can intentionally redeclare a built-in operator such as \\Im, or
    renew a class-defined label such as \\thethmAref. The former would fail
    with 'already defined'; the latter with 'undefined'. Adapt only the
    transient drawing preamble, preserving the operator body verbatim.
    """
    operator_count = 0
    renewal_count = 0
    operator_pattern = re.compile(
        r'\\DeclareMathOperator\*?\s*\{(?P<name>\\[A-Za-z@]+)\}\s*\{')
    def operator_adapter(match: re.Match[str]) -> str:
        nonlocal operator_count
        # The LaTeX declaration itself remains unchanged. Letting the target
        # relax is the standard way to replace a built-in math symbol.
        operator_count += 1
        return r'\let' + match.group('name') + r'\relax' + '\n' + match.group(0)
    preamble = operator_pattern.sub(operator_adapter, preamble)

    renewal_pattern = re.compile(r'\\renewcommand\*?\s*(?:\{\\[A-Za-z@]+\}|\\[A-Za-z@]+)')
    edits: list[tuple[int, int, str]] = []
    masked = _comment_mask(preamble)
    for match in renewal_pattern.finditer(masked):
        raw = preamble[match.start():match.end()]
        target_match = re.search(r'\\([A-Za-z@]+)(?:\}|$)', raw)
        if target_match is None:
            continue
        name = target_match.group(1)
        pos = match.end()
        # Include optional argument count and default for parameterized macros.
        while True:
            while pos < len(masked) and masked[pos].isspace(): pos += 1
            if pos < len(masked) and masked[pos] == '[':
                end = _parse_balanced_region(masked, pos, '[', ']')
                if end is None: break
                pos = end
            else:
                break
        while pos < len(masked) and masked[pos].isspace(): pos += 1
        if pos >= len(masked) or masked[pos] != '{':
            continue
        end = _parse_balanced_region(masked, pos, '{', '}')
        if end is None:
            continue
        original = preamble[match.start():end]
        fallback = re.sub(r'^\\renewcommand', r'\\newcommand', original, count=1)
        guarded = (r'\ifdefined' + '\\' + name + '\n' + original + '\n'
                   + r'\else' + '\n' + fallback + '\n' + r'\fi')
        edits.append((match.start(), end, guarded))
    for start, end, value in reversed(edits):
        preamble = preamble[:start] + value + preamble[end:]
        renewal_count += 1
    return preamble, operator_count, renewal_count

def strip_drawing_page_layout(preamble: str) -> str:
    """Avoid importing the main PDF's page geometry into cropped TikZ pages.

    In particular geometry changes standalone's origin, resulting in an almost
    blank PNG with the drawing clipped to the bottom edge.  Never edit .tex.
    """
    excluded = {'geometry', 'fullpage', 'typearea', 'a4wide', 'fancyhdr',
                'setspace', 'hyperref', 'pxjahyper', 'docmute', 'makeidx',
                'natbib', 'usebib', 'algorithm', 'epstopdf'}
    pattern = re.compile(r'\\(?:usepackage|RequirePackage)(?:\s*\[[^\]]*\])?\s*\{([^{}]+)\}')
    def filtered(match):
        names = [name.strip() for name in match.group(1).split(',')]
        valid = [name for name in names if name not in excluded]
        if not valid:
            return ''
        return match.group(0).replace(match.group(1), ','.join(valid))
    return pattern.sub(filtered, preamble)


def pandoc_operator_compatibility(source: str) -> str:
    r"""Use Pandoc's math operator definitions, not TeX-only \let\foo\relax.

    The original input is retained separately for LuaLaTeX drawings.  Pandoc's
    texmath reader treats \let\Im\relax as the literal "relax" operator and
    loses the subsequent DeclareMathOperator (which is valid in LaTeX).
    """
    prefix, sep, body = source.partition(r'\begin{document}')
    pattern = re.compile(r'\\let\s*(\\[A-Za-z@]+)\s*\\relax\s*(?=\\DeclareMathOperator\*?\s*\{\1\})')
    prefix = pattern.sub('', prefix)
    return prefix + sep + body if sep else source


def prepare_tikz_render_context(source: str, engine: str) -> tuple[str, int, int]:
    """Build a sanitized standalone preamble for TikZ/math image rendering."""
    if not re.search(r'\\begin\s*\{document\}', source):
        raise ValueError('TikZの描画には\\begin{document}を含むLaTeX原稿が必要です。')
    preamble = re.split(r'\\begin\s*\{document\}', source, maxsplit=1)[0]
    preamble = drawing_preamble_declarations(preamble)
    preamble, removed_drivers = normalize_tikz_pdf_preamble(preamble, engine)
    preamble, removed_platex_packages = omit_tikz_platex_only_packages(preamble, engine)
    preamble = strip_drawing_page_layout(preamble)
    preamble, _, _ = normalize_tikz_macro_declarations(preamble)
    jp_support = r'\usepackage{luatexja}' + '\n' if engine == 'lualatex' and re.search(r'[\u3040-\u30ff\u3400-\u9fff]', source) else ''
    head = ('\\documentclass[border=3pt]{standalone}\n'
            '\\usepackage{amsmath,amssymb}\n' + jp_support + '\\usepackage{tikz}\n' + preamble + '\n\\begin{document}\n')
    return head, removed_drivers, removed_platex_packages


# Portable PNG bounds detection/cropping. Standard library only: the macOS app
# must not require Pillow or an additional executable. The image has already
# been rasterized from the vector PDF, so this cannot change PDF fonts/labels.
def _png_content_bbox(path: Path, *, pale_limit: int = 253) -> tuple[int,int,int,int] | None:
    """Find visible RGBA/RGB/gray pixels. Return (left, top, right, bottom).

    Transparent pixels are ignored; on an opaque white background detect any
    non-white color. PNG bit depth 8 and color types 0,2,4,6 are supported.
    Unsupported/interlaced PNGs are left unchanged, never silently truncated.
    """
    import struct, zlib
    binary = path.read_bytes()
    if not binary.startswith(b'\x89PNG\r\n\x1a\n'):
        return None
    pos = 8; compressed = []; ihdr = None
    while pos + 12 <= len(binary):
        n = struct.unpack_from('>I', binary, pos)[0]
        tag = binary[pos+4:pos+8]
        payload = binary[pos+8:pos+8+n]
        pos += 12+n
        if tag == b'IHDR': ihdr = payload
        if tag == b'IDAT': compressed.append(payload)
        if tag == b'IEND': break
    if not ihdr or len(ihdr) != 13 or not compressed:return None
    width,height,depth,ct,cm,fm,interlace = struct.unpack('>IIBBBBB',ihdr)
    channels = {0:1, 2:3, 4:2, 6:4}.get(ct)
    if depth != 8 or channels is None or interlace or width*height > 100_000_000:return None
    stride = width*channels
    raw = zlib.decompress(b''.join(compressed))
    if len(raw) != height*(stride+1):return None
    rows = []
    offset=0; previous=bytearray(stride)
    for _ in range(height):
        f=raw[offset]; offset+=1
        row=bytearray(raw[offset:offset+stride]); offset+=stride
        if f == 1:
            for i in range(channels,stride):row[i]=(row[i]+row[i-channels])&255
        elif f == 2:
            for i in range(stride):row[i]=(row[i]+previous[i])&255
        elif f == 3:
            for i in range(stride):row[i]=(row[i]+((row[i-channels] if i>=channels else 0)+previous[i])//2)&255
        elif f == 4:
            for i in range(stride):
                a=row[i-channels] if i>=channels else 0
                b=previous[i];c=previous[i-channels] if i>=channels else 0
                q=a+b-c;da=abs(q-a);db=abs(q-b);dc=abs(q-c)
                row[i]=(row[i]+(a if da<=db and da<=dc else b if db<=dc else c))&255
        elif f != 0:return None
        rows.append(row); previous=row
    # Determine whether there is any transparency, irrespective of how the
    # PDF renderer encoded the background. A white page is not foreground.
    has_alpha = ct in (4,6)
    alpha_index=channels-1
    has_transparency = has_alpha and any(0 in row[alpha_index::channels] for row in rows)
    xmin=width;ymin=height;xmax=-1;ymax=-1
    for y,row in enumerate(rows):
        if has_transparency:
            channel=row[alpha_index::channels]
            left=len(channel)-len(channel.lstrip(b'\x00'))
            right=len(channel.rstrip(b'\x00'))-1
            if right<left:continue
        else:
            left=width;right=-1
            for x in range(width):
                pix=row[x*channels:(x+1)*channels]
                is_visible=(pix[0] < pale_limit if channels in (1,2) else
                            min(pix[0],pix[1],pix[2]) < pale_limit)
                if is_visible:
                    if x<left:left=x
                    right=x
            if right<left:continue
        xmin=min(xmin,left);xmax=max(xmax,right)
        ymin=min(ymin,y);ymax=max(ymax,y)
    if xmax < xmin:return None
    return xmin,ymin,xmax+1,ymax+1


def _crop_png_content(path: Path, *, margin_px: int = 8) -> tuple[int,int,int,int] | None:
    """Trim margins; prefer an optional fast codec, retain dependency-free fallback.

    macOS app users use a native CoreGraphics renderer which crops in Swift.
    Manual conversion can also work without Pillow, albeit more slowly.
    """
    try:
        from PIL import Image, ImageChops
    except ImportError:
        Image = None
    if Image is not None:
        with Image.open(path) as im:
            if im.mode in ('RGBA', 'LA') and im.getchannel('A').getextrema()[0] < 255:
                mask = im.getchannel('A')
                bbox = mask.getbbox()
            else:
                rgb = im.convert('RGB')
                mask = ImageChops.difference(rgb, Image.new('RGB', rgb.size, (255,255,255)))
                bbox = mask.getbbox()
            if bbox is None:
                return None
            left, top, right, bottom = bbox
            margin = max(4, int(margin_px))
            crop = (max(0,left-margin),max(0,top-margin),
                    min(im.width,right+margin),min(im.height,bottom+margin))
            if crop != (0,0,im.width,im.height):
                im.crop(crop).save(path,format='PNG',compress_level=6)
            return bbox
    import struct,zlib
    bbox = _png_content_bbox(path)
    if bbox is None:return None
    binary=path.read_bytes()
    pos=8;chunks=[];idat=[];ihdr=None
    while pos+12<=len(binary):
        n=struct.unpack_from('>I',binary,pos)[0]
        typ=binary[pos+4:pos+8];data=binary[pos+8:pos+8+n]
        pos+=12+n
        if typ==b'IHDR':ihdr=data
        elif typ==b'IDAT':idat.append(data)
        elif typ==b'IEND':break
        else:chunks.append((typ,data))
    width,height,depth,ct,_,_,interlace=struct.unpack('>IIBBBBB',ihdr)
    channels={0:1,2:3,4:2,6:4}.get(ct)
    if depth!=8 or channels is None or interlace:return None
    left,top,right,bottom=bbox
    bleed=max(4,int(margin_px))
    left=max(0,left-bleed);right=min(width,right+bleed)
    top=max(0,top-bleed);bottom=min(height,bottom+bleed)
    if (left,top,right,bottom)==(0,0,width,height):return bbox
    stride=width*channels
    raw=zlib.decompress(b''.join(idat));rows=[];previous=bytearray(stride);off=0
    for y in range(height):
        f=raw[off];off+=1
        row=bytearray(raw[off:off+stride]);off+=stride
        if f==1:
            for i in range(channels,stride):row[i]=(row[i]+row[i-channels])&255
        elif f==2:
            for i in range(stride):row[i]=(row[i]+previous[i])&255
        elif f==3:
            for i in range(stride):row[i]=(row[i]+((row[i-channels] if i>=channels else 0)+previous[i])//2)&255
        elif f==4:
            for i in range(stride):
                a=row[i-channels] if i>=channels else 0;b=previous[i];c=previous[i-channels] if i>=channels else 0
                q=a+b-c;da=abs(q-a);db=abs(q-b);dc=abs(q-c)
                row[i]=(row[i]+(a if da<=db and da<=dc else b if db<=dc else c))&255
        elif f!=0:return None
        if top<=y<bottom:rows.append(b'\x00'+row[left*channels:right*channels])
        previous=row
    new_header=struct.pack('>IIBBBBB',right-left,bottom-top,depth,ct,0,0,0)
    def chunk(tag,data):return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    extra=b''.join(chunk(t,d) for t,d in chunks if t not in (b'pHYs',b'PLTE',b'tRNS') or t in (b'PLTE',b'tRNS'))
    result=(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',new_header)+extra+
            chunk(b'IDAT',zlib.compress(b''.join(rows),6))+chunk(b'IEND',b''))
    path.write_bytes(result)
    return (left,top,right,bottom)


def render_standalone_fragment(body: str, head: str, cache_dir: Path, *,
                               engine: str = 'lualatex', fmt: str = 'png', dpi: int = 220,
                               input_root: Path | None = None, version_tag: str = 'v1',
                               target_width_px: int = 0) -> Path:
    """Render a TeX fragment into a cached PNG/SVG asset."""
    tex_executable = find_tex_engine(engine)
    try:
        export_kind, export_executable = choose_image_export(fmt)
    except RuntimeError:
        if fmt != 'svg':
            raise
        return render_standalone_fragment(body, head, cache_dir,
            engine=engine, fmt='png', dpi=max(dpi, 600), input_root=input_root,
            version_tag=version_tag+'-svg-unavailable',
            target_width_px=target_width_px or 4096)
    cache_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(('content-first-v5-20261121\0'+version_tag+'\0'+engine+'\0'+fmt+'\0'+export_kind+'\0'+str(dpi)+'\0'+str(target_width_px)+'\0'+head+'\0'+body).encode('utf-8')).hexdigest()[:20]
    out = (cache_dir / f'rendered_{digest}.{fmt}').resolve()
    if out.is_file() and out.stat().st_size > 0 and (out.with_name(out.name+'.pdfsize.json').is_file() or not target_width_px):
        # A prior failed helper may have left a 100--400px image in cache.
        # A cache hit must not silently keep using it after changing the
        # high-resolution render pipeline. Ignore the cache for suspiciously
        # small PNGs rather than magnifying them with CSS.
        if out.suffix.lower() == '.png' and target_width_px >= 2000:
            try:
                with out.open('rb') as cached:
                    hdr = cached.read(24)
                cached_w = int.from_bytes(hdr[16:20], 'big') if hdr.startswith(b'\x89PNG\r\n\x1a\n') else 0
                if cached_w < max(900, int(target_width_px * .35)):
                    print(f'画像キャッシュが低解像度のため再生成します: {cached_w}px', flush=True)
                    out.unlink(missing_ok=True)
                    out.with_name(out.name+'.pdfsize.json').unlink(missing_ok=True)
                else:
                    return out
            except OSError:
                out.unlink(missing_ok=True)
                out.with_name(out.name+'.pdfsize.json').unlink(missing_ok=True)
        else:
            return out
    with tempfile.TemporaryDirectory(prefix='blackboard-tex-') as td:
        tmp = Path(td)
        texfile = tmp / 'picture.tex'
        texfile.write_text(head + body + '\n\\end{document}\n', encoding='utf-8')
        cmd = [tex_executable, '-interaction=nonstopmode', '-halt-on-error', '-no-shell-escape',
               '-output-directory', str(tmp), str(texfile)]
        try:
            proc = subprocess.run(cmd, cwd=input_root or Path.cwd(), capture_output=True,
                                  text=True, encoding='utf-8', errors='replace', timeout=120)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError('TikZ/数式のコンパイルが時間切れになりました。') from exc
        except OSError as exc:
            raise RuntimeError(f'TeX engineを実行できません: {tex_executable} ({exc})') from exc
        pdf = tmp / 'picture.pdf'
        if proc.returncode or not pdf.is_file():
            tail = '\n'.join((proc.stdout + '\n' + proc.stderr).splitlines()[-24:])
            lower = tail.lower()
            if ('texmf.cnf not found' in lower or "can't find the format file" in lower or
                'mktexfmt: operation not permitted' in lower):
                raise RuntimeError('TikZ: TeX Liveの設定ファイルまたはlualatex.fmtを参照できません。\n' + tail)
            raise RuntimeError('TikZ/数式のコンパイルに失敗しました。原稿のプリアンブルに必要な'
                               '\\usepackageや\\usetikzlibraryがあるか確認してください。\n' + tail)
        pdf_width_pt = None
        pdf_height_pt = None
        pdfinfo_exe = shutil.which('pdfinfo')
        if pdfinfo_exe:
            try:
                info = subprocess.run([pdfinfo_exe,str(pdf)],capture_output=True,text=True,timeout=15)
                m = re.search(r'Page size:\s*([0-9.]+)\s*x\s*([0-9.]+)\s*pts',info.stdout)
                if m:
                    pdf_width_pt=float(m.group(1))
                    pdf_height_pt=float(m.group(2))
            except (OSError, subprocess.TimeoutExpired):pass
        # Retain detail at 100% and on HiDPI displays. Cap extreme aspect
        # ratios to avoid multi-gigabyte bitmap allocations.
        # Quartz crops the PDF content BEFORE its final high-resolution pass.
        # Never cap its requested ink width using the *full PDF page size*:
        # the page can be 30 times wider than the actual figure, which was the
        # direct cause of 100-400px images even when requesting 4096px.
        pdf_viewport_width_pt = pdf_width_pt
        if export_kind == 'pdftocairo':
            # Render a small probe and find the actual ink bbox. The PDF page
            # may be 30x wider than the figure due to TeX page layout, so
            # '-scale-to-x 4096' on the FULL page is NOT a 4096px figure.
            # Poppler can rasterize an enlarged PDF viewport directly, without
            # allocating its enormous surrounding blank canvas.
            crop_spec = None
            if target_width_px:
                probe_width = 1800
                probe_prefix = tmp / 'probe'
                probe_cmd = [export_executable, '-png', '-singlefile', '-transp',
                             '-scale-to-x', str(probe_width), '-scale-to-y', '-1',
                             str(pdf), str(probe_prefix)]
                probe_run = subprocess.run(probe_cmd, capture_output=True, text=True,
                                           encoding='utf-8', errors='replace', timeout=120)
                probe_png = tmp / 'probe.png'
                if probe_run.returncode == 0 and probe_png.is_file():
                    probe_bbox = _png_content_bbox(probe_png)
                    if probe_bbox:
                        x0,y0,x1,y1 = probe_bbox
                        bleed = 8
                        x0=max(0,x0-bleed);y0=max(0,y0-bleed)
                        x1=min(probe_width,x1+bleed)
                        # Determine the actual probe height from the PNG header.
                        with probe_png.open('rb') as inp:
                            header=inp.read(24)
                        probe_h=int.from_bytes(header[20:24], 'big')
                        y1=min(probe_h,y1+bleed)
                        crop_w=max(1,x1-x0);crop_h=max(1,y1-y0)
                        gain=min(float(target_width_px)/crop_w,
                                 12000.0/crop_h,
                                 (64_000_000.0/(crop_w*crop_h))**0.5)
                        crop_spec=(max(1,round(probe_width*gain)),
                                   max(0,round(x0*gain)),max(0,round(y0*gain)),
                                   max(1,round(crop_w*gain)),max(1,round(crop_h*gain)))
            export = [export_executable, '-png', '-singlefile', '-transp']
            if crop_spec:
                scale_width,crop_x,crop_y,crop_w,crop_h=crop_spec
                if pdf_width_pt is not None:
                    pdf_viewport_width_pt=pdf_width_pt*crop_w/scale_width
                export += ['-scale-to-x',str(scale_width),'-scale-to-y','-1',
                           '-x',str(crop_x),'-y',str(crop_y),
                           '-W',str(crop_w),'-H',str(crop_h)]
            elif target_width_px:
                export += ['-scale-to-x', str(target_width_px), '-scale-to-y', '-1']
            else:
                export += ['-r', str(dpi)]
            export += [str(pdf), str(tmp/'export')]
            imagefile = tmp / 'export.png'
        elif export_kind == 'quartz':
            # Self-contained macOS CoreGraphics helper built/signed with the app.
            # Unlike sips, this rasterizes the PDF directly at the chosen DPI.
            export = [export_executable, str(pdf), str(tmp/'export.png'), str(dpi)]
            if target_width_px:
                export.append(str(target_width_px))
            imagefile = tmp / 'export.png'
        elif export_kind == 'sips':
            export = [export_executable, '-s', 'format', 'png', str(pdf), '--out', str(tmp/'export.png')]
            imagefile = tmp / 'export.png'
            print('注意: sipsのPDF描画は低解像度の場合があります。Macアプリを更新すると高解像度のPDF描画helperを使用できます。',file=sys.stderr)
        elif export_kind == 'pdf2svg':
            export = [export_executable, str(pdf), str(tmp/'export.svg')]
            imagefile = tmp / 'export.svg'
        elif export_kind == 'pdftocairo-svg':
            export = [export_executable, '-svg', str(pdf), str(tmp/'export.svg')]
            imagefile = tmp / 'export.svg'
        elif export_kind == 'dvisvgm':
            export = [export_executable, '--pdf', '--no-fonts', '--bbox=min',
                      '--output='+str(tmp/'export.svg'), str(pdf)]
            imagefile = tmp / 'export.svg'
        else:
            export = [export_executable, str(pdf), '--export-filename='+str(tmp/'export.svg')]
            imagefile = tmp / 'export.svg'
        proc = subprocess.run(export, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
        # Many macOS TeX Live dvisvgm builds cannot read PDF files from the
        # App Sandbox (PDF backend/GS unavailable). Instead of immediately
        # rasterizing, try the DVI input that LuaLaTeX itself can produce.
        # This is still completely offline and uses the same original TeX.
        if export_kind == 'dvisvgm' and (proc.returncode or not imagefile.is_file() or imagefile.stat().st_size < 20):
            dvi_dir = tmp / 'dvi'
            dvi_dir.mkdir()
            dvi_cmd = [tex_executable, '--output-format=dvi', '-interaction=nonstopmode',
                       '-halt-on-error', '-no-shell-escape', '-output-directory', str(dvi_dir), str(texfile)]
            try:
                dvi_compile = subprocess.run(dvi_cmd, cwd=input_root or Path.cwd(),
                    capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
                dvi_file = dvi_dir / 'picture.dvi'
                if dvi_compile.returncode == 0 and dvi_file.is_file():
                    dvi_export = [export_executable, '--no-fonts', '--bbox=min',
                                  '--output='+str(imagefile), str(dvi_file)]
                    proc = subprocess.run(dvi_export, capture_output=True, text=True,
                                          encoding='utf-8', errors='replace', timeout=120)
                    if proc.returncode == 0 and imagefile.is_file() and imagefile.stat().st_size > 20:
                        print('TikZ: PDF backend不可のためDVI→SVGを使用しました。', flush=True)
            except (OSError, subprocess.TimeoutExpired):
                pass
        if proc.returncode or not imagefile.is_file() or imagefile.stat().st_size < 20:
            if fmt == 'svg':
                _FAILED_SVG_CONVERTERS.add(export_executable)
                print('注意: SVG変換を実行できないため、この図だけ高解像度PNGに切り替えます。'
                      + proc.stderr[-300:], file=sys.stderr)
                return render_standalone_fragment(body, head, cache_dir,
                    engine=engine, fmt='png', dpi=max(dpi, 600),
                    input_root=input_root, version_tag=version_tag+'-svg-fallback',
                    target_width_px=target_width_px or 4096)
            raise RuntimeError('TikZのPDFから画像への変換に失敗しました:\n' + proc.stderr[-1800:])
        shutil.copyfile(imagefile, out)
        if fmt == 'svg':
            # Never embed an unexpected non-SVG file as an image/svg+xml URL.
            snippet = out.read_bytes()[:8192]
            if b'<svg' not in snippet:
                print('注意: SVGの内容を確認できないためPNGに切り替えます。', file=sys.stderr)
                out.unlink(missing_ok=True)
                return render_standalone_fragment(body, head, cache_dir,
                    engine=engine, fmt='png', dpi=max(dpi, 600),
                    input_root=input_root, version_tag=version_tag+'-svg-invalid',
                    target_width_px=target_width_px or 4096)
        raster_width_before_crop = None
        if fmt == 'png':
            try:
                with out.open('rb') as inp:
                    header = inp.read(24)
                if header.startswith(b'\x89PNG\r\n\x1a\n'):
                    raster_width_before_crop = int.from_bytes(header[16:20], 'big')
            except OSError:
                pass
        if fmt == 'png':
            try:
                with out.open('rb') as raster:
                    header = raster.read(24)
                if header[:8] == b'\x89PNG\r\n\x1a\n':
                    w = int.from_bytes(header[16:20], 'big')
                    h = int.from_bytes(header[20:24], 'big')
                    print(f'TikZ/数式画像: {w}×{h} px（{export_kind}）', flush=True)
                    if target_width_px and w < target_width_px * .35:
                        # Never quietly ship another tiny, blurry Quartz PNG.
                        # An extreme aspect ratio can legitimately cap width,
                        # so report the renderer's actual size for diagnosis.
                        details = re.search(r'BLACKBOARD_OUTPUT_SIZE_PX=([^\s]+)', proc.stdout)
                        extra = f' / renderer={details.group(1)}' if details else ''
                        print(f'注意: PNGが目標幅に届いていません（要求 {target_width_px}px、実際 {w}px{extra}）。', file=sys.stderr)
                    if export_kind == 'quartz':
                        probe = re.search(r'BLACKBOARD_PROBE_CONTENT_PX=([^\s]+)', proc.stdout)
                        output = re.search(r'BLACKBOARD_OUTPUT_SIZE_PX=([^\s]+)', proc.stdout)
                        if probe and output:
                            print(f'TikZ/数式描画: PDF内容検出 {probe.group(1)} → 高解像度出力 {output.group(1)}', flush=True)
            except (OSError, ValueError):
                pass
        # A Poppler high-resolution viewport is already tightly cropped.
        # Decoding/recropping a 4096px image with the pure-Python PNG codec
        # could take minutes (and exhaust memory) when Pillow is unavailable.
        if fmt == 'png' and export_kind != 'quartz' and not (export_kind == 'pdftocairo' and crop_spec):
            try:
                box = _crop_png_content(out,margin_px=max(7,round(dpi/150)))
                if box is not None:
                    print(f'TikZ/数式: PNG余白を切り詰めました（描画領域 {box}）。',flush=True)
            except (ValueError, OSError, MemoryError, OverflowError) as exc:
                print(f'注意: PNG余白処理を省略しました（{exc}）。',file=sys.stderr)
        if export_kind == 'quartz' and pdf_width_pt is None:
            m = re.search(r'BLACKBOARD_PAGE_WIDTH_PT=([0-9.]+)',proc.stdout)
            if m:pdf_width_pt=float(m.group(1))
        if pdf_width_pt is not None:
            data = {'pdf_width_pt':pdf_width_pt}
            if fmt == 'png' and raster_width_before_crop:
                try:
                    with out.open('rb') as inp:
                        cropped_width = int.from_bytes(inp.read(24)[16:20], 'big')
                    # Quartz does its own vector-space crop before export;
                    # pdf_width_pt still describes the full PDF page.
                    if export_kind == 'quartz':
                        m = re.search(r'BLACKBOARD_CONTENT_WIDTH_PT=([0-9.]+)', proc.stdout)
                        if m:data['content_width_pt']=float(m.group(1))
                    elif cropped_width <= raster_width_before_crop:
                        data['content_width_pt'] = (pdf_viewport_width_pt or pdf_width_pt)*cropped_width/raster_width_before_crop
                except (OSError, ValueError):
                    pass
            out.with_name(out.name+'.pdfsize.json').write_text(
                json.dumps(data),encoding='utf-8')
    return out


def render_tikz_assets(tokens: dict[str, dict[str, str]], source: str, input_tex: Path, cache_dir: Path, *,
                       engine: str = 'lualatex', fmt: str = 'png', dpi: int = 220
                       ) -> tuple[dict[str, Path], set[Path], str, int, int]:
    if not tokens:
        return {}, set(), '', 0, 0
    tex_executable = find_tex_engine(engine)
    export_kind, export_executable = choose_image_export(fmt)
    print(f'TikZ: TeX engine = {tex_executable}', flush=True)
    print(f'TikZ: image export = {export_executable} ({export_kind})', flush=True)
    head, removed_drivers, removed_platex_packages = prepare_tikz_render_context(source, engine)
    uses_tdplot = any('tdplot_main_coords' in info['tex'] for info in tokens.values())
    if uses_tdplot:
        if not re.search(r'\\(?:usepackage|RequirePackage)(?:\[[^\]]*\])?\s*\{[^{}]*\btikz-3dplot\b', head):
            # No guesswork about viewing angles: these are set by the author.
            head = head.replace(r'\begin{document}', r'\usepackage{tikz-3dplot}' + '\n' + r'\begin{document}', 1)
            print('TikZ: tdplot_main_coords のため tikz-3dplot を一時描画用に読み込みます。', flush=True)
        if not re.search(r'\\tdplotsetmaincoords\s*\{', head) and not re.search(
                r'\\tdplotsetmaincoords\s*\{', _comment_mask(source)) and not any(
                re.search(r'\\tdplotsetmaincoords\s*\{', info['tex']) for info in tokens.values()):
            print('注意: tdplot_main_coords に対応する\\tdplotsetmaincoords{角度}{角度} が原稿に見つかりません。'
                  '表示方向を原稿側で指定してください。', file=sys.stderr)
    if removed_drivers:
        print('TikZ: 一時描画用プリアンブルからPDFモード非互換のdriver指定を'
              f'{removed_drivers} 件除外しました（元の.texは変更しません）。', flush=True)
    if removed_platex_packages:
        print('TikZ: 一時描画用プリアンブルからLuaLaTeX非対応の'
              f'pxjahyper指定を{removed_platex_packages} 件除外しました（元の.texは変更しません）。', flush=True)
    rendered: dict[str, Path] = {}
    generated: set[Path] = set()
    masked_source = _comment_mask(source)
    document_begin = masked_source.find(r'\begin{document}')
    coords_pattern = re.compile(r'\\tdplotsetmaincoords\s*\{[^{}]*\}\s*\{[^{}]*\}')
    for token, meta in tokens.items():
        fragment_head = head
        if 'tdplot_main_coords' in meta['tex']:
            token_position = masked_source.find(token)
            if token_position >= 0:
                body_before = masked_source[max(0, document_begin):token_position]
                assignments = list(coords_pattern.finditer(body_before))
                if assignments:
                    # Preserve the latest author-provided camera orientation
                    # before this figure, without applying it to earlier figures.
                    assignment = body_before[assignments[-1].start():assignments[-1].end()]
                    fragment_head = head.replace(r'\begin{document}',
                                                 assignment + '\n' + r'\begin{document}', 1)
        # Never use varwidth in a standalone image: it can truncate the right
        # side of a wide multi-node TikZ drawing. Keep a safety bleed for labels
        # outside PGF's bounding box (e.g. transform canvas arrows).
        if meta['kind'] != 'tikz':
            fragment_head = fragment_head.replace('border=3pt', 'border=4pt', 1)
        meta['render_head'] = fragment_head
        # Render PDF vectors at a fixed high pixel width. A tiny standalone
        # PDF could previously yield only 400-700px even with 1200 DPI.
        fragment_dpi = max(dpi, 600)
        meta['raster_dpi'] = fragment_dpi
        standalone_body = ('$' + meta['tex'] + '$') if meta['kind'] in ('cases*','dcases*') else meta['tex']
        path = render_standalone_fragment(standalone_body, fragment_head, cache_dir, engine=engine, fmt=fmt,
                                          dpi=fragment_dpi, input_root=input_tex.parent,
                                          version_tag='blackboard-tikz-fragment-v8-hires',
                                          target_width_px=(3072 if meta['kind']=='tikz' else 4096) if fmt=='png' else 0)
        rendered[token] = path
        generated.add(path)
    return rendered, generated, head, removed_drivers, removed_platex_packages


def _swap_token_text_for_tags(text_node, replacements: dict[str, BeautifulSoup]) -> None:
    text = str(text_node)
    token_re = re.compile('|'.join(re.escape(token) for token in replacements))
    parent = text_node.parent
    cursor = 0
    for match in token_re.finditer(text):
        if match.start() > cursor:
            parent.insert(parent.contents.index(text_node), text[cursor:match.start()])
        fragment = BeautifulSoup(str(replacements[match.group(0)]), 'html.parser')
        for child in list(fragment.contents):
            parent.insert(parent.contents.index(text_node), child)
        cursor = match.end()
    if cursor < len(text):
        parent.insert(parent.contents.index(text_node), text[cursor:])
    text_node.extract()


def replace_tikz_tokens_in_html(soup: BeautifulSoup, tokens: dict[str, dict[str, str]], rendered: dict[str, Path],
                                head: str, cache_dir: Path, input_tex: Path, *,
                                engine: str = 'lualatex', fmt: str = 'png', dpi: int = 220) -> set[Path]:
    """Replace TikZ placeholders in prose and math with rendered images."""
    if not tokens:
        return set()
    generated: set[Path] = set(rendered.values())
    token_re = re.compile('|'.join(re.escape(token) for token in tokens))

    def drawing_head_for(raw_tex: str, math_mode: bool = False) -> str:
        match = token_re.search(raw_tex)
        result = tokens[match.group(0)].get('render_head', head) if match is not None else head
        if math_mode:
            # The standalone preview wrapper without varwidth can prematurely
            # leave math mode. Use varwidth only for a *complete formula*.
            # A standalone tikzpicture, which may contain broad labels, still
            # uses the uncropped/18pt-bleed head.
            result = re.sub(r'border=\d+pt(?:,varwidth)?', 'border=3pt,varwidth', result, count=1)
        return result

    # Protected starred math can fall back to literal TeX when Pandoc rejects
    # a macro. If it contains TikZ, compile the complete block as a figure.
    for node in list(soup.select('pre.blackboard-math-fallback')):
        raw = node.get_text()
        if not token_re.search(raw):
            continue
        restored = raw
        for token, meta in tokens.items():
            restored = restored.replace(token, meta['tex'])
        path = render_standalone_fragment(restored, drawing_head_for(raw, math_mode=True), cache_dir, engine=engine,
                                          fmt=fmt, dpi=(max(dpi, 600) if fmt == 'png' else dpi), input_root=input_tex.parent,
                                          version_tag='blackboard-starred-tikz-math-v4-varwidth-hires-v2', target_width_px=(4096 if fmt=='png' else 0))
        generated.add(path)
        img = soup.new_tag('img', src=path.as_posix(),
                           attrs={'class': 'tikz-image rendered-math-image',
                                  'alt': restored, 'data-tikz-raster-dpi': str(max(dpi, 600) if fmt == 'png' else dpi)})
        node.replace_with(img)

    # MathJax fallback math can still contain embedded TikZ tokens. Compile it
    # as a single equation image without losing the original TeX source.
    for node in list(soup.select('.blackboard-math-fallback')):
        raw = node.get_text()
        if not token_re.search(raw):
            continue
        restored = raw
        for token, meta in tokens.items():
            restored = restored.replace(token, meta['tex'])
        path = render_standalone_fragment(restored, drawing_head_for(raw, math_mode=True), cache_dir, engine=engine,
                                          fmt=fmt, dpi=(max(dpi, 600) if fmt == 'png' else dpi), input_root=input_tex.parent,
                                          version_tag='blackboard-starred-tikz-math-v5-tightpng-fallback-hires-v2', target_width_px=(4096 if fmt=='png' else 0))
        generated.add(path)
        img = soup.new_tag('img', src=path.as_posix(),
                           attrs={'class': 'tikz-image rendered-math-image', 'alt': restored,
                                  'data-tikz-raster-dpi': str(max(dpi, 600) if fmt == 'png' else dpi)})
        node.replace_with(img)

    # 1) If a math element still mentions a token, render the *whole formula* as an image.
    for math in list(soup.find_all('math')):
        annotation = math.find('annotation', attrs={'encoding': 'application/x-tex'})
        if annotation is None:
            continue
        tex_expr = annotation.get_text() or ''
        if not token_re.search(tex_expr):
            continue
        restored = tex_expr
        for token, meta in tokens.items():
            restored = restored.replace(token, meta['tex'])
        display = math.get('display') == 'block'
        if re.match(r'^\s*\\begin\{(?:tikzcd|tikzpicture|equation\*?|align\*?|gather\*?|multline\*?)\}', restored):
            wrapper = restored
        else:
            wrapper = '\\[' + restored + '\\]' if display else '$' + restored + '$'
        math_dpi = (max(dpi, 600) if display else max(dpi, 1200)) if fmt == 'png' else dpi
        path = render_standalone_fragment(wrapper, drawing_head_for(tex_expr, math_mode=True), cache_dir, engine=engine, fmt=fmt, dpi=math_dpi,
                                          input_root=input_tex.parent,
                                          version_tag='blackboard-math-with-tikz-v5-tightpng-hires-v2', target_width_px=((4096 if display else 3072) if fmt=='png' else 0))
        generated.add(path)
        img = soup.new_tag('img', src=path.as_posix(),
                           attrs={'class': 'tikz-image rendered-math-image' + (' inline-fragment' if not display else ''),
                                  'alt': restored, 'data-tikz-raster-dpi': str(math_dpi)})
        if display:
            box = soup.new_tag('div', attrs={'class': 'blackboard-math-block rendered-math-image-block'})
            box.append(img)
            parent = math.parent
            if parent and parent.name == 'div' and 'blackboard-math-block' in parent.get('class', []):
                parent.replace_with(box)
            else:
                math.replace_with(box)
        else:
            span = soup.new_tag('span', attrs={'class': 'inline-rendered-fragment math-inline-tikz'})
            span.append(img)
            math.replace_with(span)

    # 2) Replace remaining plain-text tokens with their standalone images.
    token_tags: dict[str, BeautifulSoup] = {}
    for token, path in rendered.items():
        meta = tokens[token]
        if meta['kind'] in ('cases*', 'dcases*'):
            html_text = (f'<span class="inline-rendered-fragment math-inline-tikz"><img '
                         f'class="tikz-image rendered-math-image inline-fragment" '
                         f'data-tikz-raster-dpi="{meta.get("raster_dpi", dpi)}" '
                         f'src="{path.as_posix()}" alt="{meta["kind"]}" /></span>')
        elif meta['kind'] == 'tikz':
            html_text = (f'<span class="inline-rendered-fragment"><img class="tikz-image inline-fragment" '
                         f'data-tikz-raster-dpi="{meta.get("raster_dpi", dpi)}" '
                         f'src="{path.as_posix()}" alt="tikz" /></span>')
        else:
            html_text = f'<div class="rendered-tikz-block"><img class="tikz-image" src="{path.as_posix()}" alt="{meta["kind"]}" /></div>'
        token_tags[token] = BeautifulSoup(html_text, 'html.parser')

    for p in list(soup.find_all('p')):
        raw = p.get_text(strip=True)
        if raw in token_tags and len(list(p.children)) == 1:
            fragment = BeautifulSoup(str(token_tags[raw]), 'html.parser')
            replacement = fragment.find('div') or fragment.find('span') or fragment
            p.replace_with(replacement)

    for text in list(soup.find_all(string=True)):
        if text.parent and text.parent.name in ('script', 'style', 'annotation'):
            continue
        value = str(text)
        if not token_re.search(value):
            continue
        _swap_token_text_for_tags(text, token_tags)
    return generated


def render_tikz_pictures(
    source: str, input_tex: Path, cache_dir: Path, *,
    engine: str = 'lualatex', fmt: str = 'png', dpi: int = 220,
) -> tuple[str, set[Path]]:
    """Compile tikzpicture environments into cropped, cached PNG/SVG figures.

    Uses a standalone LaTeX document inheriting the author's preamble.
    Original source is not modified.  No shell escape is enabled.
    """
    pattern = re.compile(r'\\begin\{tikzpicture\}(?:\[[^\n]*?\])?[\s\S]*?\\end\{tikzpicture\}')
    # Match only live TeX: commented-out pictures and commented-out end tags
    # must not be extracted. Keep the masked text at identical offsets.
    mask_lines = []
    for line in source.splitlines(keepends=True):
        cut = len(line)
        for pos, ch in enumerate(line):
            if ch == '%' and (pos == 0 or len(line[:pos]) - len(line[:pos].rstrip('\\')) % 2 == 0):
                cut = pos
                break
        mask_lines.append(line[:cut] + ''.join('\n' if ch == '\n' else ' ' for ch in line[cut:]))
    masked = ''.join(mask_lines)
    document_start = masked.find(r'\begin{document}')
    snippets = [m for m in pattern.finditer(masked) if m.start() >= document_start] if document_start >= 0 else []
    if not snippets:
        return source, set()
    tex_executable = find_tex_engine(engine)
    export_kind, export_executable = choose_image_export(fmt)
    print(f'TikZ: TeX engine = {tex_executable}', flush=True)
    print(f'TikZ: image export = {export_executable} ({export_kind})', flush=True)
    if not re.search(r'\\begin\s*\{document\}', source):
        raise ValueError('TikZの描画には\\begin{document}を含むLaTeX原稿が必要です。')
    preamble = re.split(r'\\begin\s*\{document\}', source, maxsplit=1)[0]
    preamble = re.sub(r'\\documentclass\s*(?:\[[^\]]*\]\s*)?\{[^{}]*\}', '', preamble, count=1)
    preamble, removed_drivers = normalize_tikz_pdf_preamble(preamble, engine)
    if removed_drivers:
        print('TikZ: 一時描画用プリアンブルからPDFモード非互換のdriver指定を'
              f'{removed_drivers} 件除外しました（元の.texは変更しません）。', flush=True)
    preamble, removed_platex_packages = omit_tikz_platex_only_packages(preamble, engine)
    if removed_platex_packages:
        print('TikZ: 一時描画用プリアンブルからLuaLaTeX非対応の'
              f'pxjahyper指定を{removed_platex_packages} 件除外しました'
              '（元の.texは変更しません）。', flush=True)
    # Preserve author-defined macros, TikZ libraries, and package declarations.
    head = ('\\documentclass[border=3pt,varwidth]{standalone}\n'
            '\\usepackage{amsmath,amssymb}\n\\usepackage{tikz}\n' + preamble + '\n\\begin{document}\n')
    cache_dir.mkdir(parents=True, exist_ok=True)
    generated: set[Path] = set()
    pieces: list[str] = []
    prior = 0
    for m in snippets:
        picture = source[m.start():m.end()]
        digest = hashlib.sha256(('blackboard-tikz-v4\0'+engine+'\0'+fmt+'\0'+str(dpi)+'\0'
                                 +head+'\0'+picture).encode('utf-8')).hexdigest()[:20]
        out = (cache_dir / f'tikz_{digest}.{fmt}').resolve()
        if not out.is_file() or out.stat().st_size == 0:
            with tempfile.TemporaryDirectory(prefix='blackboard-tikz-') as td:
                tmp = Path(td)
                texfile = tmp / 'picture.tex'
                texfile.write_text(head + picture + '\n\\end{document}\n', encoding='utf-8')
                cmd = [tex_executable, '-interaction=nonstopmode', '-halt-on-error', '-no-shell-escape',
                       '-output-directory', str(tmp), str(texfile)]
                try:
                    proc = subprocess.run(cmd, cwd=input_tex.parent, capture_output=True,
                                          text=True, encoding='utf-8', errors='replace', timeout=120)
                except subprocess.TimeoutExpired as exc:
                    raise RuntimeError(f'TikZのコンパイルが時間切れになりました（図{len(generated)+1}）。') from exc
                except OSError as exc:
                    raise RuntimeError(
                        f'TikZ用TeX engineを実行できません: {tex_executable} ({exc})。'
                        'インストールの有無ではなく、Sandboxの実行制限の可能性があります。'
                    ) from exc
                pdf = tmp / 'picture.pdf'
                if proc.returncode or not pdf.is_file():
                    tail = '\n'.join((proc.stdout+'\n'+proc.stderr).splitlines()[-24:])
                    lower = tail.lower()
                    if ('texmf.cnf not found' in lower or
                        "can't find the format file" in lower or
                        'mktexfmt: operation not permitted' in lower):
                        raise RuntimeError(
                            'TikZ: TeX Liveの設定ファイルまたはlualatex.fmtを参照できません。'
                            'TeX Live 2026を再インストールせず、更新版アプリで再ビルドし、'
                            '必要に応じて「TeX Liveフォルダを選択」から'
                            'インストール先（例: /usr/local/texlive/2026）を選択してください。\n'
                            + tail)
                    raise RuntimeError('TikZのコンパイルに失敗しました。原稿のプリアンブルに'
                                       '必要な\\usepackageや\\usetikzlibraryがあるか確認してください。\n'+tail)
                if export_kind == 'pdftocairo':
                    export = [export_executable, '-png', '-singlefile', '-transp', '-r', str(dpi),
                              str(pdf), str(tmp/'export')]
                    imagefile = tmp / 'export.png'
                elif export_kind == 'sips':
                    # Core macOS converter. Its pixel resolution may differ
                    # from Poppler; no third-party binaries are needed.
                    export = [export_executable, '-s', 'format', 'png', str(pdf),
                              '--out', str(tmp/'export.png')]
                    imagefile = tmp / 'export.png'
                elif export_kind == 'pdf2svg':
                    export = [export_executable, str(pdf), str(tmp/'export.svg')]
                    imagefile = tmp / 'export.svg'
                else:
                    export = [export_executable, str(pdf), '--export-filename='+str(tmp/'export.svg')]
                    imagefile = tmp / 'export.svg'
                try:
                    proc = subprocess.run(export, capture_output=True, text=True, encoding='utf-8',
                                          errors='replace', timeout=120)
                except OSError as exc:
                    raise RuntimeError(f'図の画像変換ツールを実行できません: {export_executable} ({exc})') from exc
                if proc.returncode or not imagefile.is_file():
                    raise RuntimeError('TikZのPDFから画像への変換に失敗しました:\n'+proc.stderr[-1800:])
                shutil.copyfile(imagefile, out)
        generated.add(out)
        # Pandoc understands this as a standard LaTeX graphic, even inside a figure.
        pieces.extend((source[prior:m.start()], '\\includegraphics{' + out.as_posix() + '}'))
        prior = m.end()
    source = ''.join(pieces) + source[prior:]
    return source, generated


def pandoc_executable() -> str:
    """Prefer the helper signed into the macOS app; otherwise use CLI PATH."""
    bundled = os.environ.get('BLACKBOARD_PANDOC', '')
    if bundled:
        if not Path(bundled).is_file():
            raise RuntimeError(f'アプリ内Pandocが見つかりません: {bundled}')
        return bundled
    found = shutil.which('pandoc')
    if found:
        return found
    raise RuntimeError('Pandocが見つかりません。PATHとインストール先を確認してください。')


def detect_pandoc_math_option() -> str:
    completed = subprocess.run([pandoc_executable(),'--version'], capture_output=True, text=True, check=True)
    m = re.search(r'^pandoc\s+(\d+)\.(\d+)', completed.stdout)
    if m and (int(m.group(1)),int(m.group(2))) >= (3,11):
        return '--math-method=mathml'
    return '--mathml'


def paragraph_token(element) -> str:
    return element.get_text(' ', strip=True)


def make_folds(soup: BeautifulSoup, folds: dict[str, tuple[str,str]]) -> None:
    # Pandoc transforms standard proof environments into div.proof containers.
    for div in list(soup.select('div.proof')):
        detail = soup.new_tag('details', attrs={'class': 'fold-block fold-proof'})
        summary = soup.new_tag('summary')
        summary.string = 'Proof'
        first = div.find('p', recursive=False)
        if first:
            first_em = first.find('em', recursive=False)
            if first_em and first.contents and first.contents[0] is first_em:
                # Pandoc wraps the *entire theorem body* in an outer <em> for
                # theorem styles other than definition. A proof nested inside
                # such a theorem is emitted as:
                #   <p><em><em>Proof heading.</em> Proof body ...</em></p>
                # The previous implementation moved ALL of the outer <em> to
                # <summary>, whose display:flex turned proof prose and inline
                # math into ultra-narrow vertical columns. Only extract the
                # innermost, leading heading <em>; keep the proof in .fold-body.
                heading_em = first_em
                leading = next((node for node in first_em.contents
                                if not (isinstance(node, str) and not node.strip())), None)
                if getattr(leading, 'name', None) == 'em':
                    heading_em = leading
                summary.clear()
                if heading_em.contents:
                    tail = heading_em.contents[-1]
                    if isinstance(tail, str) and tail.endswith('.'):
                        tail.replace_with(tail[:-1])
                for node in list(heading_em.contents):
                    summary.append(node.extract())
                heading_em.decompose()
                if first_em is not heading_em and first_em.contents:
                    initial = first_em.contents[0]
                    if isinstance(initial, str):
                        initial.replace_with(initial.lstrip())
                if first.contents and isinstance(first.contents[0], str):
                    first.contents[0].replace_with(first.contents[0].lstrip())
                if not summary.get_text(' ',strip=True):
                    summary.string = 'Proof'
        body = soup.new_tag('div', attrs={'class':'fold-body'})
        for child in list(div.contents):
            body.append(child.extract())
        detail.append(summary)
        detail.append(body)
        div.replace_with(detail)

    for p in list(soup.find_all('p')):
        key = paragraph_token(p)
        if key not in folds:
            continue
        kind, title = folds[key]
        marker = soup.new_tag('div', attrs={'class':'fold-marker','data-fold-marker':kind})
        if kind == 'begin':
            marker['data-fold-title'] = title
        p.replace_with(marker)

    for marker in reversed(list(soup.select('[data-fold-marker="begin"]'))):
        end = None
        for sibling in marker.next_siblings:
            if getattr(sibling,'get',lambda key: None)('data-fold-marker') == 'end':
                end = sibling
                break
        if end is None:
            raise ValueError('details の begin/end が一致しません。節をまたぐ details も利用できません。')
        detail = soup.new_tag('details', attrs={'class':'fold-block fold-extra'})
        summary = soup.new_tag('summary')
        summary.string = marker.get('data-fold-title','詳細')
        body = soup.new_tag('div', attrs={'class':'fold-body'})
        while marker.next_sibling is not end:
            body.append(marker.next_sibling.extract())
        detail.append(summary)
        detail.append(body)
        end.decompose()
        marker.replace_with(detail)
    if soup.select('[data-fold-marker]'):
        raise ValueError('details の開始・終了コマンドの対応を確認してください。')



def make_pinboxes(soup: BeautifulSoup, pinboxes: dict[str, tuple[str,str,str]]) -> None:
    """Turn pinbox markers into arbitrary, manually pinnable content blocks.

    The markers must be siblings inside one section or fold. This also avoids
    inadvertently moving section headings into a pin window.
    """
    for p in list(soup.find_all('p')):
        token = paragraph_token(p)
        if token not in pinboxes:
            continue
        marker = soup.new_tag('div', attrs={'data-pinbox-marker':token})
        p.replace_with(marker)

    seen_ids = {tag['id'] for tag in soup.select('[id]')}
    for marker in reversed(list(soup.select('[data-pinbox-marker]'))):
        token = marker['data-pinbox-marker']
        kind, title, label = pinboxes[token]
        if kind != 'begin':
            continue
        end = None
        for sibling in marker.next_siblings:
            if getattr(sibling, 'get', lambda k: None)('data-pinbox-marker'):
                end_token = sibling['data-pinbox-marker']
                if pinboxes[end_token][0] == 'end':
                    end = sibling
                    break
        if end is None:
            raise ValueError('pinbox の開始と終了が一致しません（sectionをまたぐことはできません）。')
        block_id = label or f'blackboard-pinbox-{token[-8:-3]}'
        if block_id in seen_ids:
            raise ValueError(f'pinbox のラベルが重複しています: {block_id}')
        seen_ids.add(block_id)
        block = soup.new_tag('div', attrs={'class':'pinbox', 'id':block_id})
        heading = soup.new_tag('div', attrs={'class':'pinbox-title'})
        heading.string = title
        content = soup.new_tag('div', attrs={'class':'pinbox-body'})
        while marker.next_sibling is not end:
            content.append(marker.next_sibling.extract())
        block.append(heading)
        block.append(content)
        end.decompose()
        marker.replace_with(block)
    if soup.select('[data-pinbox-marker]'):
        raise ValueError('pinbox の開始・終了が一致していません。')


def make_events(soup: BeautifulSoup, events: dict[str, tuple[str,str]]) -> None:
    found = set()
    for p in list(soup.find_all('p')):
        key = paragraph_token(p)
        if key not in events:
            continue
        kind, label = events[key]
        tag = soup.new_tag('div', attrs={'class':'pin-event',f'data-{kind}':label,'aria-hidden':'true'})
        p.replace_with(tag)
        found.add(key)
    missing = sorted(set(events)-found)
    if missing:
        raise ValueError('ピンイベントを配置できませんでした: '+', '.join(missing))


def embed_local_images(soup: BeautifulSoup, input_root: Path, tikz_files: set[Path] | None = None,
                       project_root: Path | None = None, tikz_dpi: int = 220) -> set[Path]:
    assets: set[Path] = set()
    for img in list(soup.find_all('img')):
        original = img.get('src','')
        if not original or original.startswith(('data:','http://','https://','//')):
            continue
        path = (input_root / original).resolve()
        ensure_within_project(path, project_root)
        if not path.is_file():
            raise FileNotFoundError(f'図が見つかりません: {original}（基準: {input_root}）')
        media_type = MEDIA_TYPES.get(path.suffix.lower())
        if not media_type:
            raise ValueError(f'HTML埋め込み非対応の図形式: {path.suffix}（PNG/JPEG/SVG等に変換してください）')
        img['src']='data:'+media_type+';base64,'+base64.b64encode(path.read_bytes()).decode('ascii')
        if tikz_files and path in tikz_files:
            img['class'] = list(dict.fromkeys([*img.get('class', []), 'tikz-image']))
            # sips renders PDFs at roughly 72 pixels/inch; pdftocairo uses --tikz-dpi.
            # Keep original physical size unless the image would exceed the screen.
            img['data-tikz-output'] = 'png' if path.suffix.lower() == '.png' else 'svg'
            geometry_file = path.with_name(path.name+'.pdfsize.json')
            if geometry_file.is_file():
                try:
                    geometry=json.loads(geometry_file.read_text(encoding='utf-8'))
                    points=float(geometry.get('content_width_pt') or geometry['pdf_width_pt'])
                    if 0 < points < 100000:
                        img['data-tikz-pdf-width-pt']=f'{points:.4f}'
                except (OSError, ValueError, KeyError, TypeError):pass
            if path.suffix.lower() == '.png':
                # sips uses PDF native point-resolution while Poppler honors -r.
                raster_kind, _ = choose_image_export('png')
                if not img.get('data-tikz-raster-dpi'):
                    img['data-tikz-raster-dpi'] = str(tikz_dpi if raster_kind in ('pdftocairo', 'quartz') else 72)
            # Images inserted inside math must remain inline, not be wrapped in
            # <figure> (that would invalidate inline markup and break baseline).
            inside_inline_math = ('inline-fragment' in img.get('class', []) or
                                  img.find_parent(class_='inline-rendered-fragment') is not None)
            inside_math_block = img.find_parent(class_='rendered-math-image-block') is not None
            inside_tikz_block = img.find_parent(class_='rendered-tikz-block') is not None
            if not (inside_inline_math or inside_math_block or inside_tikz_block):
                if img.find_parent('figure') is None:
                    figure = soup.new_tag('figure', attrs={'class':'tikz-figure'})
                    img.wrap(figure)
                else:
                    img.find_parent('figure')['class'] = list(dict.fromkeys([*img.find_parent('figure').get('class', []), 'tikz-figure']))
        keep_inline = ('inline-fragment' in img.get('class', []) or
                       img.find_parent(class_='inline-rendered-fragment') is not None or
                       img.find_parent(class_='rendered-math-image-block') is not None or
                       img.find_parent(class_='rendered-tikz-block') is not None)
        cell = img.find_parent(class_='blackboard-layout-cell')
        owner = img.find_parent('figure')
        needs_local_owner = cell is not None and owner is not cell and (owner is None or cell not in owner.parents)
        if not keep_inline and (owner is None or needs_local_owner) and img.find_parent('a') is None:
            figure = soup.new_tag('figure', attrs={'class': 'blackboard-inline-figure'})
            paragraph = img.parent
            if cell is not None and paragraph.name == 'p' and all(child is img or (isinstance(child,str) and not child.strip()) for child in paragraph.contents):
                paragraph.replace_with(figure)
                figure.append(img.extract())
            else:
                img.wrap(figure)
        assets.add(path)
    return assets



# Citation records are resolved from local BibTeX files; no remote requests or
# additional Python modules are needed.  The original .tex/.bib stay untouched.
_CITE_RE = re.compile(
    r'\\(citep|citet|cite)(\*?)(?:\[([^\]\n]*)\])?(?:\[([^\]\n]*)\])?\{([^{}\n]+)\}'
)
_BIB_COMMAND_RE = re.compile(r'\\(?:bibliography|addbibresource)\s*\{([^{}]+)\}')
_CITE_TOKEN_RE = re.compile(r'BLACKBOARDCITATION\d{5}END')


def bibliography_metadata(source: str, input_tex: Path, project_root: Path | None
                          ) -> tuple[str, dict[str, dict], list[Path], list[str]]:
    """Load project-local bibliography and remove commands that Pandoc won't expand.

    Pandoc's BibTeX reader yields CSL-JSON metadata even without citeproc/CSL styles.
    """
    bibfiles: list[Path] = []
    def replace_bib(m: re.Match[str]) -> str:
        command = m.group(0).split('{',1)[0]
        names = m.group(1).split(',') if 'addbibresource' not in command else [m.group(1)]
        for item in names:
            name = item.strip()
            if not name:
                continue
            requested = input_tex.parent / name
            if not requested.suffix:
                requested = requested.with_suffix('.bib')
            path = requested.resolve()
            ensure_within_project(path, project_root)
            if not path.is_file():
                print(f'警告: BibTeXファイルを見つけられません: {name}（探索先: {path}）。'
                      '本文の変換を続行し、未解決の引用はそのまま表示します。', file=sys.stderr)
                continue
            if path not in bibfiles:
                bibfiles.append(path)
        return ''
    source = _BIB_COMMAND_RE.sub(replace_bib, source)
    source = re.sub(r'\\bibliographystyle\s*\{[^{}]*\}', '', source)
    source = re.sub(r'\\printbibliography(?:\[[^\]\n]*\])?', '', source)
    nocited: list[str] = []
    def remove_nocite(m: re.Match[str]) -> str:
        nocited.extend(k.strip() for k in m.group(1).split(',') if k.strip())
        return ''
    source = re.sub(r'\\nocite\s*\{([^{}]*)\}', remove_nocite, source)
    entries: dict[str, dict] = {}
    if bibfiles:
        proc = subprocess.run(
            [pandoc_executable(), '-f', 'bibtex', '-t', 'csljson', *map(str, bibfiles)],
            capture_output=True, text=True, encoding='utf-8'
        )
        if proc.returncode:
            raise RuntimeError('BibTeXの読み込みに失敗しました:\n' + proc.stderr)
        try:
            items = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError('Pandocから参考文献データを読み取れませんでした') from exc
        for item in items:
            if item.get('id'):
                entries[str(item['id'])] = item
    return source, entries, bibfiles, nocited


def citation_tokens(source: str) -> tuple[str, dict[str,dict], list[str]]:
    """Protect citations from Pandoc, retain citation kind and first-use order."""
    citations: dict[str,dict] = {}
    order: list[str] = []
    def repl(m: re.Match[str]) -> str:
        keylist = [k.strip() for k in m.group(5).split(',') if k.strip()]
        for key in keylist:
            if key not in order:
                order.append(key)
        token = f'BLACKBOARDCITATION{len(citations):05d}END'
        # The first optional argument is a suffix; with two, prefix then suffix.
        a, b = m.group(3), m.group(4)
        prefix, suffix = ((a, b) if b is not None else ('', a or ''))
        citations[token] = {'kind': m.group(1), 'keys': keylist,
                            'prefix': prefix or '', 'suffix': suffix or ''}
        return token
    # Ignore whole-line TeX comments to avoid ghost citations.
    lines = []
    for line in source.splitlines(keepends=True):
        lines.append(line if line.lstrip().startswith('%') else _CITE_RE.sub(repl, line))
    return ''.join(lines), citations, order


def csl_year(entry: dict) -> str:
    dates = entry.get('issued') or entry.get('published') or {}
    parts = dates.get('date-parts', []) if isinstance(dates, dict) else []
    if parts and parts[0]:
        return str(parts[0][0])
    return str(entry.get('year') or 'n.d.')


def csl_short_author(entry: dict) -> str:
    authors = entry.get('author') or entry.get('editor') or []
    if not authors:
        return str(entry.get('title', 'Unknown'))
    names = [p.get('family') or p.get('literal') or p.get('given') or '?'
             for p in authors]
    if len(names) == 1: return names[0]
    if len(names) == 2: return names[0] + ' & ' + names[1]
    return names[0] + ' et al.'


def csl_full_author(entry: dict) -> str:
    authors = entry.get('author') or entry.get('editor') or []
    names = []
    for person in authors:
        names.append((person.get('family','') + ', ' + person.get('given','')).strip(' ,')
                     if person.get('family') else str(person.get('literal') or person.get('given') or ''))
    return '; '.join(names) if names else csl_short_author(entry)


def add_bibliography(soup: BeautifulSoup, entries: dict[str,dict], order: list[str],
                     nocited: list[str]) -> dict[str,dict]:
    """Append final References section, with plain metadata for client toggles."""
    used = list(order)
    for key in nocited:
        keys = list(entries) if key == '*' else [key]
        for item in keys:
            if item not in used:
                used.append(item)
    known = [key for key in used if key in entries]
    unknown = [key for key in used if key not in entries]
    if unknown:
        print('警告: BibTeXに存在しない引用キー: ' + ', '.join(unknown), file=sys.stderr)
    if not known:
        return {}
    sec = soup.new_tag('section', attrs={'id':'references', 'class':'level1 references-section'})
    heading = soup.new_tag('h1'); heading.string = 'References'; sec.append(heading)
    listing = soup.new_tag('ol', attrs={'class':'references-list'})
    lookup = {}
    for index,key in enumerate(known, 1):
        entry = entries[key]
        anchor_id = 'reference-' + hashlib.sha1(key.encode('utf-8')).hexdigest()[:14]
        li = soup.new_tag('li', attrs={'id':anchor_id, 'data-ref-key':key,
                                       'data-ref-index':str(index),
                                       'data-ref-author':csl_short_author(entry),
                                       'data-ref-year':csl_year(entry)})
        author = soup.new_tag('span', attrs={'class':'ref-full-authors'})
        author.string = csl_full_author(entry)
        li.append(author)
        year = soup.new_tag('span', attrs={'class':'ref-year'})
        year.string = f' ({csl_year(entry)}). '
        li.append(year)
        title = soup.new_tag('em', attrs={'class':'ref-title'})
        title.string = str(entry.get('title') or key)
        li.append(title)
        for field in ('container-title','volume','issue','page','publisher'):
            if entry.get(field):
                part = soup.new_tag('span', attrs={'class':'ref-detail'})
                part.string = '. ' + str(entry[field])
                li.append(part)
        doi = str(entry.get('DOI') or '').strip()
        if doi and re.fullmatch(r'[A-Za-z0-9._;/():+%-]+', doi):
            part = soup.new_tag('a',attrs={'class':'reference-doi','href':'https://doi.org/'+doi})
            part.string = ' DOI: ' + doi
            li.append(part)
        li.append(soup.new_string('.'))
        listing.append(li)
        lookup[key] = {'id':anchor_id, 'index':index, 'author':csl_short_author(entry),
                       'year':csl_year(entry)}
    sec.append(listing)
    soup.append(sec)
    return lookup


def render_citations(soup: BeautifulSoup, citations: dict[str,dict],
                     lookup: dict[str,dict]) -> int:
    """Replace sentinels as inline linked citations. JS swaps text without recompile."""
    total = 0
    for node in list(soup.find_all(string=_CITE_TOKEN_RE)):
        pieces = _CITE_TOKEN_RE.split(str(node))
        tokens = _CITE_TOKEN_RE.findall(str(node))
        if not tokens:
            continue
        for n, chunk in enumerate(pieces):
            if chunk:
                node.insert_before(soup.new_string(chunk))
            if n < len(tokens):
                datum = citations.get(tokens[n])
                if datum is None:
                    continue
                keys = datum['keys']
                first = next((lookup[k] for k in keys if k in lookup), None)
                tag = soup.new_tag('a' if first else 'span', attrs={
                    'class':'citation-link' if first else 'citation-unresolved',
                    'data-citation-keys':json.dumps(keys,ensure_ascii=False),
                    'data-citation-kind':datum['kind'],
                    'data-citation-prefix':datum['prefix'],
                    'data-citation-suffix':datum['suffix']})
                if first:
                    tag['href'] = '#' + first['id']
                    tag['aria-label'] = '参考文献: ' + ', '.join(keys)
                terms = [f"{lookup[k]['author']}, {lookup[k]['year']}" if k in lookup else k+' ?' for k in keys]
                tag.string = '(' + '; '.join(terms) + ')'
                node.insert_before(tag)
                total += 1
        node.extract()
    return total


def prepare_footnotes(soup: BeautifulSoup) -> int:
    """Preserve Pandoc endnotes as an accessible fallback and popup source."""
    notes = soup.select_one('section.footnotes')
    if not notes:
        return 0
    ol = notes.find('ol', recursive=False)
    if ol is None:
        return 0
    count = len(ol.find_all('li', recursive=False))
    notes['class'] = list(dict.fromkeys(notes.get('class', []) + ['footnote-section']))
    h = soup.new_tag('h2'); h.string='脚注一覧'
    notes.insert(0,h)
    fold = soup.new_tag('details', attrs={'class':'footnote-list-fold'})
    heading = soup.new_tag('summary'); heading.string='脚注一覧を表示'
    fold.append(heading)
    ol.extract(); fold.append(ol)
    notes.append(fold)
    for ref in soup.select('a.footnote-ref'):
        ref['title'] = '脚注を表示（クリックまたはマウス操作）'
    return count


def _metadata_without_thanks(raw: str) -> tuple[str, list[str]]:
    """Extract balanced author thanks in a non-executing way."""
    notes: list[str] = []
    output = []
    pos = 0
    for match in re.finditer(r'\\thanks\s*\{', raw):
        end = _end_brace(raw, match.end())
        if end is None:
            continue
        output.append(raw[pos:match.start()])
        notes.append(raw[match.end():end-1])
        output.append(f'BLACKBOARDTHANKSMARK{len(notes):03d}END')
        pos = end
    output.append(raw[pos:])
    return ''.join(output), notes


def _render_metadata_html(raw: str, soup: BeautifulSoup) -> list:
    """Render math in title/author/date with Pandoc; keep original TeX semantics."""
    raw = raw.replace(r'\and', '  ·  ').replace('\\\\', '\n\n')
    snippet = ('\\documentclass{article}\n\\begin{document}\n' + raw + '\n\\end{document}\n')
    result = subprocess.run([pandoc_executable(), '-f','latex','-t','html',detect_pandoc_math_option()],
                            input=snippet, text=True, encoding='utf-8', capture_output=True)
    if result.returncode:
        text = soup.new_string(plain_metadata(raw))
        return [text]
    parsed = BeautifulSoup(result.stdout, 'html.parser')
    children = []
    for tag in list(parsed.contents):
        if tag.name == 'p':
            children.extend(list(tag.contents))
        else:
            children.append(tag)
    return children



def render_today_in_metadata(value: str | None, lang: str = 'ja') -> str | None:
    """Expand LaTeX \\today in date metadata at HTML conversion time.

    Uses the local calendar date of the computer performing conversion.
    Only the transient HTML metadata is affected; input TeX stays unchanged.
    """
    if value is None or r'\today' not in value:
        return value
    local_date = datetime.now().astimezone().date()
    if lang.lower().startswith('ja'):
        printed = f'{local_date.year}年{local_date.month}月{local_date.day}日'
    else:
        printed = f'{local_date.strftime("%B")} {local_date.day}, {local_date.year}'
    return re.sub(r'\\today(?![A-Za-z@])', lambda _: printed, value)


def append_rich_metadata(soup: BeautifulSoup, title_raw: str | None,
                         author_raw: str | None, date_raw: str | None) -> None:
    if not (title_raw or author_raw or date_raw):
        return
    header = soup.new_tag('header',attrs={'class':'title'})
    if title_raw:
        h1 = soup.new_tag('h1')
        for node in _render_metadata_html(title_raw, soup): h1.append(node)
        header.append(h1)
    if author_raw:
        clean_author, notes = _metadata_without_thanks(author_raw)
        p = soup.new_tag('p', attrs={'class':'board-author'})
        for node in _render_metadata_html(clean_author, soup): p.append(node)
        for text_node in list(p.find_all(string=True)):
            if 'BLACKBOARDTHANKSMARK' not in str(text_node): continue
            raw_str = str(text_node)
            parts = re.split(r'(BLACKBOARDTHANKSMARK\d{3}END)',raw_str)
            for part in parts:
                match = re.fullmatch(r'BLACKBOARDTHANKSMARK(\d{3})END',part)
                if match:
                    index = int(match.group(1)) - 1
                    ref = soup.new_tag('sup',attrs={'class':'title-thanks-ref'})
                    anchor = soup.new_tag('a',attrs={'href':f'#title-thanks-{index+1}'})
                    anchor.string = '†' if index==0 else f'†{index+1}'
                    ref.append(anchor)
                    text_node.insert_before(ref)
                elif part:
                    text_node.insert_before(soup.new_string(part))
            text_node.extract()
        header.append(p)
        if notes:
            notes_container = soup.new_tag('div', attrs={'class':'title-thanks-list'})
            for index, note in enumerate(notes,1):
                note_el = soup.new_tag('p',attrs={'id':f'title-thanks-{index}'})
                note_el.append('† ')
                for node in _render_metadata_html(note, soup): note_el.append(node)
                notes_container.append(note_el)
            header.append(notes_container)
    if date_raw:
        p=soup.new_tag('p')
        for node in _render_metadata_html(date_raw, soup): p.append(node)
        header.append(p)
    soup.insert(0,header)


def wrap_html(body: str, title: str, style: str, script: str, lang: str, mathjax: str) -> str:
    return f'''<!doctype html>
<html lang="{html.escape(lang,quote=True)}" data-theme="dark">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title or 'Infinite Blackboard')}</title>
<style>{style}</style></head><body>
<div id="top-progress" aria-hidden="true"></div>
<div id="toolbar">
  <button class="tool" id="settings-toggle" aria-expanded="false" aria-controls="settings-panel">文字サイズ・本文幅</button>
  <button class="tool" id="toc-toggle">目次</button>
  <button class="tool" id="memo-toggle" aria-controls="memo-menu">メモ ＋</button>
  <button class="tool" id="section-all" title="section・subsectionの開閉">章をすべて閉じる</button>
  <button class="tool" id="fold-all" title="証明・詳細の開閉">証明・詳細を展開</button>
  <button class="tool" id="reset-pins">固定配置をリセット</button>
  <span class="tool tool-hint">j / k: スクロール</span>
</div>
<aside id="settings-panel" aria-label="表示設定" hidden>
  <div class="settings-heading"><span>文字サイズ・本文の右端位置</span><button type="button" class="tool" id="settings-close" aria-label="表示設定を閉じる">閉じる ×</button></div>
  <div class="settings-item"><label for="board-font-size"><span>本文の文字サイズ</span><output id="board-font-value" for="board-font-size">20 pt</output></label><input type="range" id="board-font-size" min="12" max="70" step="1" value="20"></div>
  <div class="settings-item"><label for="pin-font-size"><span>ピンの文字サイズ（全体）</span><output id="pin-font-value" for="pin-font-size">17 px</output></label><input type="range" id="pin-font-size" min="12" max="36" step="1" value="17"></div>
  <div class="settings-item"><label for="board-right-edge"><span>本文の右端位置</span><output id="board-right-value" for="board-right-edge">78%</output></label><input type="range" id="board-right-edge" min="45" max="100" step="1" value="78"></div>
  <div class="settings-actions"><button class="tool" id="reset-fonts">文字サイズを初期化</button><button class="tool" id="reset-width">本文の幅を初期化</button></div>
  <details id="advanced-settings" class="advanced-settings">
    <summary>詳細設定（配色・数式・参考文献・脚注）</summary>
    <div class="advanced-settings-body">
      <div class="settings-item"><label for="math-gap"><span>独立行の数式の上下余白</span><output id="math-gap-value" for="math-gap">0.70 em</output></label><input type="range" id="math-gap" min="40" max="180" step="5" value="70"></div>
      <div class="settings-actions"><button class="tool" id="reset-math-gap">数式余白を初期化</button></div>
      <div class="side-heading">フォント</div>
      <div class="settings-item"><label for="body-font-family">本文のフォント</label>
        <select id="body-font-family">
          <option value="standard">標準（OSの設定）</option>
          <option value="gothic">ゴシック体（日本語）</option>
          <option value="mincho">明朝体（日本語）</option>
          <option value="serif">Serif（欧文主体）</option>
          <option value="sans">Sans-serif（欧文主体）</option>
        </select></div>
      <div class="settings-item"><label for="math-font-family">数式のフォント</label>
        <select id="math-font-family">
          <option value="standard">標準（利用可能な数式フォント）</option>
          <option value="stix">STIX Two Math</option>
          <option value="latinmodern">Latin Modern Math</option>
          <option value="cambria">Cambria Math</option>
        </select></div>
      <div class="settings-actions"><button class="tool" id="reset-font-families">フォントを初期化</button></div>
      <p class="settings-note">端末にないフォントは代替フォントを使います。TikZ画像・MathJaxで画像化した数式は画像なので、ここでフォントを変更しても描き直されません。</p>
      <div class="side-heading">配色</div>
      <div class="settings-actions settings-theme"><button class="tool" id="theme-toggle">明暗切替（暗）</button></div>
      <div class="settings-colors">
        <label for="color-page">背景色<input type="color" id="color-page" value="#0c1916"></label>
        <label for="color-ink">文字色<input type="color" id="color-ink" value="#e8f3ed"></label>
        <label for="color-accent">強調色<input type="color" id="color-accent" value="#91e2c4"></label>
      </div>
      <div class="settings-actions"><button class="tool" id="reset-colors">配色を初期化</button></div>
      <div class="side-heading">参考文献・脚注</div>
      <div class="settings-item"><label for="citation-style">引用の表示方式</label><select id="citation-style"><option value="author-year">著者・年</option><option value="numeric">番号 [1]</option></select></div>
      <div class="settings-item"><label for="cite-default">&#92;cite の表示形式</label><select id="cite-default"><option value="parenthetical">括弧型 (著者, 年)</option><option value="textual">文章型 著者 (年)</option></select></div>
      <label class="settings-checkbox"><input type="checkbox" id="popups-enabled" checked>ポップアップ全体のON/OFF</label>
      <label class="settings-checkbox"><input type="checkbox" id="citation-tooltips" checked>引用のポップアップを表示</label>
      <label class="settings-checkbox"><input type="checkbox" id="footnote-tooltips" checked>脚注のポップアップを表示</label>
      <p class="settings-note">引用はクリックすると最後のReferencesへ移動します。脚注番号はクリック・タップでも開けます。</p>
      <p class="settings-note">数式余白はem単位で、本文・ピンそれぞれの文字サイズに追従します。配色は暗色・明色それぞれ個別に保存されます。今後の追加設定も原則こちらに配置します。</p>
    </div>
  </details>
  <p class="settings-note">変更は即時反映されます。対応ブラウザでは設定が保存されます。本文の右端を広げると目次やピンと重なる場合があります。各ピンの A− / A+ で個別に文字サイズも調整できます。</p>
</aside>
<aside id="memo-menu" aria-label="メモ一覧" hidden>
  <div class="settings-heading">発表中のメモ</div>
  <button class="tool" id="memo-new" type="button">＋ 新しいメモ</button>
  <div id="memo-list"></div>
  <p id="memo-save-status" class="settings-note"></p>
</aside>
<main id="board">{body}</main>
<nav id="toc" aria-label="目次"><div class="side-heading">Contents</div><div id="toc-links"></div></nav>
<div id="pins-layer" aria-label="固定された定理・定義・図"></div>
<div id="pin-status" role="status">固定中の資料はありません</div>
<div id="annotation-popover" class="annotation-popover" role="tooltip" hidden></div>
<script>
window.MathJax = {{tex:{{packages:['base','ams','newcommand','noundefined']}},svg:{{fontCache:'none'}},startup:{{typeset:false}}}};
</script>
<script>{mathjax}</script>
<script>{script}</script>
</body></html>
'''



# Maintain LaTeX anchors and basic equation numbering independently of Pandoc.
# Pandoc's --mathml reader retains equation labels in annotation TeX but does
# not automatically create usable eqref IDs or a displayed equation number.
_NUMBERED_MATH_ENV = re.compile(r'\\begin\{(?P<env>equation|align|gather|multline|flalign|alignat)\}(?P<body>[\s\S]*?)\\end\{(?P=env)\}')
_EQUATION_LABEL = re.compile(r'\\label\s*\{([^{}]+)\}')
_APPENDIX_MARKER = 'BLACKBOARDAPPENDIXBOUNDARYEND'


def collect_equation_numbers(source: str) -> dict[str,str]:
    r"""Compute labelled math counters, including section resets and appendix.

    This deliberately supports only the common LaTeX sectioning commands and
    direct \numberwithin/\counterwithin declarations.  A fresh .aux overrides
    the result when the author's document uses custom \theequation formats.
    """
    masked = _comment_mask(strip_latex_comment_environments(source))
    pos = masked.find(r'\begin{document}')
    if pos < 0: return {}
    body = masked[pos:]
    relations = discover_counter_relationships(source)
    parent, print_prefix = relations.get('equation', (None, False))
    section_values = {name: 0 for name in _SECTION_COUNTER_NAMES}
    appendix = False
    current_number = 0
    previous_parent = None
    result: dict[str, str] = {}

    section_event = re.compile(
        r'\\(?P<name>section|subsection|subsubsection|paragraph|subparagraph)'
        r'(?P<star>\*)?\s*(?:\[[^\]\n]*\]\s*)?\{')
    events: list[tuple[int, str, object]] = []
    equations = list(_NUMBERED_MATH_ENV.finditer(body))
    for match in section_event.finditer(body):
        if not any(math.start() <= match.start() < math.end() for math in equations):
            events.append((match.start(), 'section', match))
    for match in re.finditer(r'\\appendix\b', body):
        if not any(math.start() <= match.start() < math.end() for math in equations):
            events.append((match.start(), 'appendix', match))
    for match in equations:
        events.append((match.start(), 'math', match))
    events.sort(key=lambda item: item[0])

    def section_number(name: str) -> str:
        level = _SECTION_COUNTER_NAMES.index(name)
        pieces = []
        for i in range(level + 1):
            item = _SECTION_COUNTER_NAMES[i]
            n = section_values[item]
            pieces.append(_alpha_section_number(n) if appendix and i == 0 and n else str(n))
        return '.'.join(pieces)

    for _, kind, match in events:
        if kind == 'appendix':
            appendix = True
            section_values = {name: 0 for name in _SECTION_COUNTER_NAMES}
            continue
        if kind == 'section':
            if not match.group('star'):
                name = match.group('name')
                index = _SECTION_COUNTER_NAMES.index(name)
                section_values[name] += 1
                for descendant in _SECTION_COUNTER_NAMES[index + 1:]:
                    section_values[descendant] = 0
            continue
        rows = (re.split(r'(?<!\\)\\\\(?:\[[^\]]*\])?', match.group('body'))
                if match.group('env') != 'equation' else [match.group('body')])
        for row in rows:
            label = _EQUATION_LABEL.search(row)
            notag = bool(re.search(r'\\(?:notag|nonumber)\b', row))
            tag = re.search(r'\\tag\*?\s*\{([^{}]+)\}', row)
            parent_number = (section_number(parent) if parent in _SECTION_COUNTER_NAMES
                             else '0' if parent else '')
            if parent and parent_number != previous_parent:
                current_number = 0
                previous_parent = parent_number
            if not notag and not tag:
                current_number += 1
            if label and not notag:
                number = (tag.group(1) if tag else
                          (parent_number + '.' if parent and print_prefix else '') + str(current_number))
                result[label.group(1)] = number
    return result


def _alpha_section_number(n: int) -> str:
    """The sequence A, B, ..., Z, AA, AB, ... used by \appendix."""
    result = ''
    while n:
        n, r = divmod(n - 1, 26)
        result = chr(65 + r) + result
    return result


def attach_equation_anchors(soup: BeautifulSoup, numbers: dict[str,str]) -> int:
    """Connect math annotations to equation labels and their visible HTML anchors."""
    found=0
    for math in soup.select('math'):
        ann=math.find('annotation',attrs={'encoding':'application/x-tex'})
        if not ann:continue
        for label in _EQUATION_LABEL.findall(ann.get_text()):
            if label not in numbers:continue
            if soup.find(id=label):continue
            math['id']=label
            math['data-blackboard-equation-number']=numbers[label]
            container=math.parent
            if container and container.name=='div' and 'blackboard-math-block' in container.get('class',[]):
                container['class']=list(dict.fromkeys([*container.get('class',[]),'numbered-math-block']))
                displayed=soup.new_tag('span',attrs={'class':'blackboard-equation-number','aria-hidden':'true'})
                displayed.string='('+numbers[label]+')'
                container.append(displayed)
            found+=1
    for fallback in soup.select('.blackboard-math-fallback'):
        for label in _EQUATION_LABEL.findall(fallback.get_text()):
            if label in numbers and not soup.find(id=label):
                fallback['id']=label
                fallback['data-blackboard-equation-number']=numbers[label]
                found+=1
    return found


def mark_appendix_in_source(source: str) -> str:
    before,sep,after=source.partition(r'\begin{document}')
    if not sep:return source
    return before+sep+re.sub(r'\\appendix\b', '\\n\\n'+_APPENDIX_MARKER+'\\n\\n',after)


def restore_appendix(soup: BeautifulSoup,lang: str='ja') -> int:
    """Annotate appendix headings, including letters, TOC and crossrefs."""
    markers=[node for node in soup.find_all(string=True) if _APPENDIX_MARKER in str(node)]
    if not markers:return 0
    first=markers[0]
    start=first.parent.find_next('section',class_='level1')
    for marker in markers:
        parent=marker.parent
        if parent and parent.name=='p' and parent.get_text(strip=True)==_APPENDIX_MARKER:
            parent.decompose()
        else:marker.replace_with(str(marker).replace(_APPENDIX_MARKER,''))
    if not start:return 0
    roots=soup.select('section.level1')
    if start not in roots:return 0
    def alpha(n):
        out=''
        while n:
            n,r=divmod(n-1,26);out=chr(65+r)+out
        return out
    count=0
    for sec in roots[roots.index(start):]:
        count+=1
        letter=alpha(count)
        sec['data-blackboard-section-number']=letter
        sec['class']=list(dict.fromkeys([*sec.get('class',[]),'blackboard-appendix']))
        h1=sec.find('h1',recursive=False)
        if h1 and not h1.get_text(strip=True).startswith(('Appendix ', '付録 ')):
            prefix=('付録 ' if lang.startswith('ja') else 'Appendix ')+letter+'　'
            h1.insert(0,prefix)
        for idx,sub in enumerate(sec.select('section.level2'),1):
            sub['data-blackboard-section-number']=f'{letter}.{idx}'
    return count


def annotate_section_references(soup: BeautifulSoup) -> int:
    """Assign LaTeX-style section numbers and titles for HTML cross-references.

    An ordinary \ref prints the number, while link tooltips expose the exact
    target heading.  Starred/unnumbered sections remain unnumbered.
    Appendix A/B labels already assigned by restore_appendix are preserved.
    """
    counters = [0] * 6
    count = 0
    for section in soup.find_all('section'):
        level = next((i for i in range(1, 7)
                      if 'level' + str(i) in section.get('class', [])), None)
        if level is None:
            continue
        heading = section.find('h' + str(level), recursive=False)
        if heading is None:
            continue
        title = heading.get_text(' ', strip=True)
        section['data-blackboard-section-title'] = title
        unnumbered = ('unnumbered' in section.get('class', [])
                      or 'unnumbered' in heading.get('class', []))
        if unnumbered:
            continue
        existing = section.get('data-blackboard-section-number', '')
        if existing:
            # The appendix pass assigned e.g. A and A.1.  Respect it.
            number = existing
        else:
            parent = section.find_parent('section')
            parent_number = parent.get('data-blackboard-section-number', '') if parent else ''
            if parent_number and re.match(r'^[A-Z](?:\.|$)', parent_number):
                siblings = [s for s in section.find_previous_siblings('section')
                            if 'unnumbered' not in s.get('class', [])
                            and any('level' + str(i) in s.get('class', []) for i in range(1, 7))]
                number = parent_number + '.' + str(len(siblings) + 1)
            else:
                counters[level - 1] += 1
                for i in range(level, 6):
                    counters[i] = 0
                number = '.'.join(str(counters[i]) for i in range(level))
            section['data-blackboard-section-number'] = number
        count += 1
    return count


def read_recent_latex_aux(input_tex: Path) -> dict[str, str]:
    """Read authoritative \newlabel numbers from a fresh adjacent .aux file.

    Never run LaTeX as part of resolving references.  Outdated aux files are
    ignored to avoid silently presenting stale reference numbers.
    """
    aux = input_tex.with_suffix('.aux')
    if not aux.is_file() or aux.stat().st_mtime_ns < input_tex.stat().st_mtime_ns:
        return {}
    try:
        raw = aux.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return {}
    labels: dict[str, str] = {}
    for m in re.finditer(r'\\newlabel\s*\{([^{}]+)\}\s*\{', raw):
        if m.group(1).endswith('@cref'):
            continue
        outer_end = _end_brace(raw, m.end())
        if outer_end is None:
            continue
        content = raw[m.end():outer_end-1]
        i = 0
        values = []
        while i < len(content):
            while i < len(content) and content[i].isspace():
                i += 1
            if i >= len(content) or content[i] != '{':
                break
            end = _end_brace(content, i+1)
            if end is None:
                break
            values.append(content[i+1:end-1]); i = end
        if values and re.fullmatch(r'[0-9A-Za-z]+(?:[.\-][0-9A-Za-z]+)*', values[0]):
            labels[m.group(1)] = values[0]
    return labels


def apply_latex_aux_numbers(soup: BeautifulSoup, labels: dict[str, str]) -> int:
    count = 0
    for label, number in labels.items():
        target = soup.find(id=label)
        if target is None:
            continue
        target['data-blackboard-latex-number'] = number
        # The actual LaTeX output takes precedence over Pandoc's sequential
        # guesses and our static structural fallback. Never number a starred
        # theorem just because a label inside it inherits the last counter.
        if ('blackboard-theorem' in target.get('class', [])
                and target.get('data-blackboard-theorem-starred') != 'true'):
            target['data-blackboard-theorem-number'] = number
            _replace_theorem_number(target, number)
        if target.has_attr('data-blackboard-equation-number'):
            target['data-blackboard-equation-number'] = number
            container = target.find_parent('div', class_='blackboard-math-block')
            if container is not None:
                displayed = container.select_one('.blackboard-equation-number')
                if displayed is not None:
                    displayed.string = '(' + number + ')'
        count += 1
    return count


# Labels and references are resolved after Pandoc constructs actual HTML anchors.
# This avoids relying on zref-clever/cleveref implementations inside Pandoc.
_CROSSREF_COMMAND = re.compile(
    r'\\(?P<name>zcref|zcrefwithpage|Cref|cref|autoref|eqref|nameref|pageref|subref|ref)'
    r'(?P<star>\*)?\s*\{(?P<labels>[^{}\n]+)\}'
)
_CROSSREF_TOKEN = re.compile(r'BLACKBOARDCROSSREF\d{6}END')


def tokenize_crossrefs(source: str) -> tuple[str, dict[str, tuple[str, str, bool]]]:
    """Replace reference commands in document body with stable text tokens.

    Keep the entire preamble unchanged (it may define reference macros).
    """
    before, sep, after = source.partition(r'\begin{document}')
    if not sep:
        return source, {}
    refs: dict[str, tuple[str, str, bool]] = {}
    def replacement(match):
        token = f'BLACKBOARDCROSSREF{len(refs):06d}END'
        refs[token] = (match.group('name'), match.group('labels'), bool(match.group('star')))
        return token
    return before + sep + _CROSSREF_COMMAND.sub(replacement, after), refs


def restore_crossrefs(soup: BeautifulSoup, refs: dict[str, tuple[str, str, bool]],
                      lang: str = 'ja', name_overrides: dict[tuple[str,str],str] | None = None
                      ) -> tuple[int, list[str]]:
    """Link to real HTML anchor IDs, using observed headings as reference labels.

    Numbered theorem environments are recognized by their strong heading; for
    unnumbered targets display the heading/text instead of inventing numbers.
    """
    if not refs:
        return 0, []
    missing: set[str] = set()
    linked = 0
    kind_names_en = {'definition':'Definition','proposition':'Proposition','theorem':'Theorem',
                     'lemma':'Lemma','corollary':'Corollary','example':'Example',
                     'remark':'Remark','conjecture':'Conjecture','question':'Question',
                     'section':'Section','figure':'Figure','table':'Table','subfigure':'Figure','subtable':'Table','equation':'Equation'}
    kind_names_ja = {'definition':'定義','proposition':'命題','theorem':'定理',
                     'lemma':'補題','corollary':'系','example':'例',
                     'remark':'注意','conjecture':'予想','question':'問題',
                     'section':'節','figure':'図','table':'表','subfigure':'図','subtable':'表','equation':'式'}
    default_names = kind_names_ja if lang.startswith('ja') else kind_names_en
    name_overrides = name_overrides or {}

    def describe_target(label: str, command: str) -> tuple[str, bool, str]:
        target = soup.find(id=label)
        if target is None:
            missing.add(label)
            return ('??', False, '')
        # LaTeX may attach the label to a span inside the section.
        if target.name not in ('section', 'figure', 'math') and not target.has_attr('data-theorem-kind'):
            enclosing = target.find_parent('section')
            if enclosing is not None and enclosing.get('id') == label:
                target = enclosing
        classes = target.get('class', [])
        heading = None
        kind = next((x for x in classes if x in kind_names_en), '')
        if target.has_attr('data-blackboard-layout-kind'):
            kind = target['data-blackboard-layout-kind']
            heading = target.find(class_='blackboard-layout-caption',recursive=False)
        elif target.name == 'section':
            kind = 'section'
            heading = target.find(re.compile('^h[1-6]$'),recursive=False)
        elif target.name == 'figure':
            kind='figure'
            heading=target.find('figcaption')
        elif target.name in ('math','span','pre') or 'blackboard-math-block' in classes:
            kind='equation'
        elif 'blackboard-theorem' in classes:
            heading = target.select_one('p > strong')
        if heading is None and 'blackboard-theorem' in classes:
            heading = target.find('strong')
        if heading is None and not kind:
            heading=target.find(re.compile('^h[1-6]$')) if hasattr(target,'find') else None
        raw_heading = heading.get_text(' ',strip=True) if heading else ''
        num_match = re.search(r'(?<![\d])\d+(?:\.\d+)*', raw_heading)
        number = (target.get('data-blackboard-latex-number', '')
                  or target.get('data-blackboard-layout-number', '')
                  or target.get('data-blackboard-theorem-number', '')
                  or target.get('data-blackboard-equation-number', '')
                  or target.get('data-blackboard-section-number', '')
                  or (num_match.group(0) if num_match else ''))
        if kind == 'equation' and not number:
            math = target if target.name == 'math' else target.find('math') if hasattr(target,'find') else None
            if math:
                ann = math.find('annotation')
                number_match = re.search(r'\\tag\s*\{([^{}]+)\}',ann.get_text() if ann else '')
                number = number_match.group(1) if number_match else ''
        if command == 'subref':
            value = target.get('data-blackboard-subnumber') or number or label
        elif command in ('ref','pageref'):
            value = number or raw_heading or label
        elif command == 'eqref':
            value = '(' + number + ')' if number else (raw_heading or label)
        elif command == 'nameref':
            value = raw_heading or label
        else:
            # Names in the author's preamble take precedence over UI language.
            # e.g. \newtheorem{prop}{Proposition} must remain Proposition.
            env = target.get('data-theorem-environment', '')
            authored = target.get('data-theorem-heading', '')
            active_command = ('Crefname' if command == 'Cref' else
                              'crefname' if command == 'cref' else
                              'autoref' if command == 'autoref' else 'crefname')
            display_kind = (name_overrides.get((active_command, env))
                            or name_overrides.get((active_command, kind))
                            or authored or default_names.get(kind, ''))
            if not display_kind and raw_heading:
                display_kind = re.sub(r'\s*\d+(?:\.\d+)*\s*$', '',raw_heading).strip(' .:')
            value = ' '.join(x for x in [display_kind,number] if x) or raw_heading or label
        # Full referent is discoverable by hovering the link, even for plain
        # \ref{sec:...} which correctly displays only a section number.
        title = target.get('data-blackboard-section-title', '')
        if title:
            detail = f'{number}  {title}'.strip()
        elif raw_heading:
            detail = raw_heading
        else:
            detail = value
        return (value, True, detail)

    from urllib.parse import quote
    for text in list(soup.find_all(string=True)):
        if text.parent is None or text.parent.name in ('script','style','annotation'):
            continue
        value = str(text)
        if not _CROSSREF_TOKEN.search(value):
            continue
        pieces = _CROSSREF_TOKEN.split(value)
        matches = list(_CROSSREF_TOKEN.finditer(value))
        if pieces[0]:
            text.insert_before(pieces[0])
        for index, match in enumerate(matches):
            command, raw_labels, starred = refs[match.group()]
            for j,label in enumerate(raw_labels.split(',')):
                label = label.strip()
                if not label:
                    continue
                if j:
                    text.insert_before(', ')
                display, found, detail = describe_target(label, command)
                if found and not starred:
                    anchor = soup.new_tag('a', href='#'+quote(label,safe=''),
                                           attrs={'class':'crossref-link', 'data-ref-label':label})
                    anchor.string = display
                    anchor['title'] = detail
                    anchor['aria-label'] = detail
                    text.insert_before(anchor)
                    linked += 1
                else:
                    span = soup.new_tag('span',attrs={'class':'crossref-missing' if not found else 'crossref-plain'})
                    span.string = display
                    text.insert_before(span)
            if pieces[index+1]:
                text.insert_before(pieces[index+1])
        text.extract()
    return linked, sorted(missing)



# Ruled tabular environments require the author's rules and column widths.
# Pandoc sometimes treats \\ inside a shortstack as another table row, even
# when it is nested inside a cell. Preserve the LaTeX structure separately.
_RULED_TABLE_START = re.compile(r'\\begin\s*\{tabular\}(?:\s*\[[^\]]*\])?\s*\{([^{}]+)\}')
_RULED_TABLE_TOKEN = re.compile(r'BLACKBOARDRULEDTABLE\d{5}END')


def tokenize_ruled_tables(source: str) -> tuple[str, dict[str, tuple[str, str]]]:
    # Prevent tokenization of dormant TeX content in the comment environment.
    masked = _comment_mask(source)
    comment_env = re.compile(r'\\begin\{comment\}[\s\S]*?\\end\{comment\}')
    for match in reversed(list(comment_env.finditer(masked))):
        masked = masked[:match.start()] + ' ' * (match.end() - match.start()) + masked[match.end():]
    parts: list[str] = []
    saved: dict[str, tuple[str,str]] = {}
    cursor = 0
    for match in _RULED_TABLE_START.finditer(masked):
        if match.start() < cursor:
            continue
        end_match = re.search(r'\\end\s*\{tabular\}', masked[match.end():])
        if not end_match:
            continue
        end = match.end() + end_match.start()
        after = match.end() + end_match.end()
        content = source[match.end():end]
        if not re.search(r'\\(?:hline|cline\s*\{|toprule|midrule|bottomrule)', content):
            continue
        key = f'BLACKBOARDRULEDTABLE{len(saved):05d}END'
        saved[key]=(match.group(1),content)
        parts.extend([source[cursor:match.start()], chr(10)*2 + key + chr(10)*2])
        cursor = after
    if not saved:
        return source, saved
    parts.append(source[cursor:])
    return ''.join(parts), saved


def _split_latex_table(text: str, row: bool) -> list[str]:
    out: list[str] = []
    depth = 0
    start = 0
    cursor = 0
    while cursor < len(text):
        ch = text[cursor]
        if ch == '\\':
            if cursor+1 < len(text) and text[cursor+1] == '\\' and depth == 0 and row:
                out.append(text[start:cursor]); cursor += 2
                # row break may carry optional extra space [1ex]
                if cursor < len(text) and text[cursor] == '[':
                    end = _parse_balanced_region(text,cursor,'[',']')
                    if end: cursor=end
                start=cursor
                continue
            cursor+=2; continue
        if ch == '{': depth+=1
        elif ch == '}': depth=max(0,depth-1)
        elif ch == '&' and depth == 0 and not row:
            out.append(text[start:cursor]);start=cursor+1
        cursor+=1
    out.append(text[start:])
    return out


def _latex_table_rule_prefix(text: str) -> tuple[str, list[tuple[str,int,int]]]:
    rules=[]
    while True:
        candidate = re.match(r'\s*\\(?:hline|toprule|midrule|bottomrule)(?:\s*)',text)
        if candidate:
            rules.append(('all',0,0));text=text[candidate.end():];continue
        candidate=re.match(r'\s*\\cline\s*\{\s*(\d+)\s*-\s*(\d+)\s*\}',text)
        if candidate:
            rules.append(('span',int(candidate.group(1)),int(candidate.group(2))))
            text=text[candidate.end():];continue
        break
    return text, rules


def _table_spec(spec: str) -> tuple[int, set[int]]:
    # Bars denote a border before the next column, or after the last column.
    bars=set();index=0;i=0
    while i < len(spec):
        ch=spec[i]
        if ch in '|!':
            if ch=='!':
                i+=1
                if i < len(spec) and spec[i]=='{':
                    end=_parse_balanced_region(spec,i,'{','}')
                    i=end or (i+1)
                continue
            bars.add(index)
        elif ch in 'lcr':index+=1
        elif ch in 'pmb' and i+1 < len(spec) and spec[i+1]=='{':
            end=_parse_balanced_region(spec,i+1,'{','}')
            index+=1;i=(end or i+2)-1
        elif ch=='@' and i+1 < len(spec) and spec[i+1]=='{':
            end=_parse_balanced_region(spec,i+1,'{','}')
            i=(end or i+2)-1
        i+=1
    return index,bars


def restore_ruled_tables(soup: BeautifulSoup, tables: dict[str,tuple[str,str]],
                          latex_preamble: str) -> tuple[int, list[str]]:
    if not tables:return 0,[]
    errors=[]
    render_cache={}
    def render_latex(fragment: str) -> str:
        fragment=fragment.strip()
        if not fragment:return ''
        if fragment in render_cache:return render_cache[fragment]
        # Pandoc suppresses unknown \shortstack and incorrectly merges rows.
        if fragment.startswith(r'\shortstack{'):
            region_start=fragment.index('{')
            region_end=_parse_balanced_region(fragment,region_start,'{','}')
            if region_end is not None and not fragment[region_end:].strip():
                inner=fragment[region_start+1:region_end-1]
                pieces=_split_latex_table(inner, True)
                result='<span class="blackboard-shortstack">' + '<br/>'.join(render_latex(x) for x in pieces) + '</span>'
                render_cache[fragment]=result
                return result
        tex=latex_preamble+chr(10)+r'\begin{document}'+chr(10)+fragment+chr(10)+r'\end{document}'+chr(10)
        cmd=[pandoc_executable(),'-f','latex','-t','html',detect_pandoc_math_option()]
        try:
            p=subprocess.run(cmd,input=tex,text=True,encoding='utf-8',capture_output=True,timeout=20)
            if p.returncode:raise RuntimeError(p.stderr[-400:])
            cell=BeautifulSoup(p.stdout,'html.parser')
            for node in cell.select('p'):
                if node.parent.name=='[document]':node.unwrap()
            result=str(cell).strip()
        except Exception as exc:
            from html import escape
            result=escape(fragment)
            errors.append(str(exc)[:200])
        render_cache[fragment]=result
        return result

    restored=0
    for text in list(soup.find_all(string=True)):
        key=str(text).strip()
        if key not in tables: continue
        spec,content=tables[key]
        num_cols,bars=_table_spec(spec)
        raw_rows=[]; trailing=[]
        for row in _split_latex_table(content,True):
            row,rules=_latex_table_rule_prefix(row)
            if not row.strip():
                trailing.extend(rules);continue
            raw_rows.append((row,rules))
        parsed=[]
        for raw,rules in raw_rows:
            cells=_split_latex_table(raw,False)
            cleaned=[]
            for c in cells:
                c=c.strip()
                mt=re.match(r'^\\multicolumn\s*\{(\d+)\}\s*\{([^}]*)\}\s*\{',c)
                if mt:
                    beg=mt.end()-1
                    end=_parse_balanced_region(c,beg,'{','}')
                    if end and not c[end:].strip():
                        cleaned.append((c[beg+1:end-1],int(mt.group(1)),mt.group(2)));continue
                cleaned.append((c,1,''))
            parsed.append((cleaned,rules))
        # Do not silently invent content in an all-empty extra trailing column.
        # The authored c|ccc example declares 4 columns but uses only 3.
        real_cols=max((sum(x[1] for x in row) for row,_ in parsed),default=0)
        if real_cols>num_cols:
            errors.append(f'tabular: {real_cols} data columns for {num_cols} declared columns')
        num_cols=max(num_cols,real_cols)
        last_nonempty=0
        for cells,_ in parsed:
            col=0
            for val,span,_ in cells:
                if val.strip():last_nonempty=max(last_nonempty,col+span)
                col+=span
        rule_last=max((stop for _,rules in parsed for kind,start,stop in rules if kind=='span'),default=0)
        protected_right=(num_cols in bars or rule_last>=num_cols)
        if last_nonempty and last_nonempty<num_cols and not protected_right:
            # When an author declares c|ccc but supplies only three meaningful
            # cells, do not create an empty fourth column. Log the discrepancy.
            errors.append(f'tabular: 列指定 {num_cols} 列の末尾 {num_cols-last_nonempty} 列に内容がありません。空列を表示から除外します。')
            num_cols=last_nonempty
        wrapper=soup.new_tag('div',attrs={'class':'blackboard-ruled-table-wrap'})
        table=soup.new_tag('table',attrs={'class':'blackboard-ruled-table'})
        body=soup.new_tag('tbody')
        for cells,rules in parsed:
            tr=soup.new_tag('tr'); col=0
            for value,span,align in cells:
                if col>=num_cols:break
                tag=soup.new_tag('td')
                span=min(span,num_cols-col)
                if span>1:tag['colspan']=str(span)
                classes=[]
                if col in bars or '|' in align[:1]:classes.append('blackboard-vrule-left')
                if col+span in bars or '|' in align[-1:]:classes.append('blackboard-vrule-right')
                if any(a=='all' or (a=='span' and start<=col+1<=stop)
                       for a,start,stop in rules):classes.append('blackboard-hrule-top')
                if sum(a=='all' for a,_,_ in rules)>1: classes.append('blackboard-hrule-double')
                if classes:tag['class']=classes
                html=render_latex(value)
                for x in list(BeautifulSoup(html,'html.parser').contents):tag.append(x)
                tr.append(tag);col+=span
            while col<num_cols:
                td=soup.new_tag('td')
                classes=[]
                if col in bars:classes.append('blackboard-vrule-left')
                if col+1 in bars:classes.append('blackboard-vrule-right')
                if any(a=='all' or (a=='span' and start<=col+1<=stop) for a,start,stop in rules):classes.append('blackboard-hrule-top')
                if classes:td['class']=classes
                tr.append(td);col+=1
            body.append(tr)
        if trailing and body.find_all('tr',recursive=False):
            for cell in body.find_all('tr',recursive=False)[-1].find_all('td',recursive=False):
                cell['class']=list(dict.fromkeys([*cell.get('class',[]),'blackboard-hrule-bottom']))
        table.append(body);wrapper.append(table)
        parent=text.parent
        if parent.name=='p' and len(parent.get_text(strip=True))==len(key):parent.replace_with(wrapper)
        else:text.replace_with(wrapper)
        restored+=1
    return restored,errors

# Layout commands are parsed before Pandoc discards their width/alignment.  Keep
# the content in the original conversion stream (rather than running a second
# converter), so all existing math, theorem, citation and image tokens survive.
_LAYOUT_CELLS = {'minipage', 'subfigure', 'subtable', 'parbox'}
_LAYOUT_FLOATS = {'figure', 'figure*', 'table', 'table*'}
_LAYOUT_ENV = re.compile(r'\\(begin|end)\s*\{(minipage|subfigure|subtable|figure\*?|table\*?)\}')
_LAYOUT_SCAN = re.compile(r'\\begin\s*\{(?:minipage|subfigure|subtable|figure\*?|table\*?)\}|\\parbox(?![A-Za-z@])|\\caption(?:of)?\*?(?![A-Za-z@])')
_LAYOUT_TOKEN = re.compile(r'BLACKBOARDLAYOUT(\d{6})([BEJ])END')


def _layout_mask(text: str) -> str:
    mask = _comment_mask(text)
    # Do not interpret examples in verbatim/code or inline \verb.
    literal = re.compile(r'\\begin\{(verbatim\*?|Verbatim|lstlisting|minted)\}[\s\S]*?\\end\{\1\}|\\verb\*?([^\sA-Za-z])[^\n]*?\2')
    for m in reversed(list(literal.finditer(text))):
        mask = mask[:m.start()] + ''.join('\n' if c == '\n' else ' ' for c in mask[m.start():m.end()]) + mask[m.end():]
    return mask


def _layout_length(raw: str, *, positive: bool = True) -> str | None:
    raw = re.sub(r'\s+', '', raw)
    m = re.fullmatch(r'([+-]?(?:\d+(?:\.\d*)?|\.\d+))?\\(textwidth|linewidth|columnwidth|hsize)', raw)
    if m:
        n = float(m.group(1) or 1)
        return f'{100*n:g}%' if n >= 0 else None
    m = re.fullmatch(r'([+-]?(?:\d+(?:\.\d*)?|\.\d+))(pt|bp|cm|mm|in|em|ex|pc|px|sp)', raw)
    if m:
        n = float(m.group(1)); unit = m.group(2)
        if positive and n < 0: return None
        if unit == 'bp': unit = 'pt'
        if unit == 'sp': n /= 65536; unit = 'pt'
        return f'{n:g}{unit}'
    if raw == '0': return '0px'
    return None


def tokenize_layouts(source: str):
    """Return a single Pandoc stream and reversible structural markers.

    Supports common subcaption environments, not the legacy subfigure macro.
    Floats without layout commands remain in Pandoc's existing path.
    """
    before, sep, body = source.partition(r'\begin{document}')
    if not sep: return source, {}
    mask = _layout_mask(body)
    records = {}
    counters = {'figure': 0, 'table': 0}
    warned = set()

    def marker(key, edge): return f'BLACKBOARDLAYOUT{key}{edge}END'
    def new_record(kind, **kw):
        key = f'{len(records):06d}'
        records[key] = dict(kind=kind, **kw)
        return key, records[key]
    def wrap(key, content):
        return '\n\n' + marker(key, 'B') + '\n\n' + content + '\n\n' + marker(key, 'E') + '\n\n'
    def skip(i, limit):
        while i < limit and mask[i].isspace(): i += 1
        return i
    def args(i, limit, opener, closer):
        i = skip(i, limit)
        if i >= limit or mask[i] != opener: return None, i
        end = _parse_balanced_region(mask, i, opener, closer)
        if end is None or end > limit: return None, i
        return body[i+1:end-1], end
    def opts(i, limit):
        values = []
        while len(values) < 3:
            value, end = args(i, limit, '[', ']')
            if value is None: break
            values.append(value.strip()); i = end
        return values, i
    def environment_end(start, limit, env):
        depth = 1
        for m in _LAYOUT_ENV.finditer(mask, start, limit):
            if m.group(2) != env: continue
            depth += 1 if m.group(1) == 'begin' else -1
            if depth == 0: return m.start(), m.end()
        return None
    def length(raw, fallback):
        result = _layout_length(raw)
        if result is None:
            warned.add(raw.strip()); return fallback
        return result
    def cell_data(kind, options, width):
        pos = options[0] if options else 'c'
        data = dict(width=length(width, '100%'), align={'t':'flex-start','b':'flex-end','c':'center'}.get(pos,'center'))
        if len(options) > 1: data['height'] = length(options[1], 'auto')
        if len(options) > 2: data['inner_align'] = {'t':'flex-start','b':'flex-end','c':'center','s':'space-between'}.get(options[2], 'flex-start')
        return data
    def lead_alignment(a,b, record):
        m = re.match(r'\s*\\(centering|raggedright|raggedleft)(?![A-Za-z@])', mask[a:b])
        if m:
            record['text_align'] = {'centering':'center','raggedright':'left','raggedleft':'right'}[m.group(1)]
            return a + m.end()
        return a
    def set_float_number(ctx):
        if not ctx.get('number'):
            kind = ctx['kind'].rstrip('*')
            counters[kind] += 1; ctx['number'] = str(counters[kind])
        return ctx['number']
    def label_after(end, limit):
        m = re.match(r'\s*\\label\s*\{([^{}\n]+)\}', mask[end:limit])
        return (m.group(1), end + m.end()) if m else ('', end)
    def gap_info(raw):
        # A blank line or explicit paragraph/line break is not a horizontal join.
        # A percent comment consumes its endline, as in TeX.
        raw = re.sub(r'(?<!\\)%[^\n]*(?:\n|$)', '', raw)
        if re.search(r'\n[ \t]*\n', raw): return None
        s = raw.strip()
        if not s: return ('fixed', '0.25em' if raw else '0px')
        if s in (r'\hfill', r'\hfil', r'\hspace{\fill}', r'\hspace*{\fill}'): return ('fill','0px')
        if s in (r'\quad', r'\qquad'): return ('fixed', '1em' if s == r'\quad' else '2em')
        m = re.fullmatch(r'\\hspace\*?\s*\{([^{}]+)\}', s)
        if m:
            val = _layout_length(m.group(1))
            if val is not None: return ('fixed',val)
        return None
    def process(a,b, ctx=None, parent_float=None):
        out=[]; cursor=a; previous_cell=False
        while cursor < b:
            m = _LAYOUT_SCAN.search(mask,cursor,b)
            if not m: out.append(body[cursor:b]); break
            start=m.start(); end=m.end(); raw=m.group(); key=None; record=None; replacement=None; is_cell=False
            if raw.startswith(r'\begin'):
                env = re.search(r'\{([^}]+)\}',raw).group(1)
                pair=environment_end(end,b,env)
                if pair:
                    inner_end, after=pair
                    if env in _LAYOUT_FLOATS:
                        # Non-layout floats retain the previous conversion.
                        kind=env.rstrip('*')
                        if not re.search(r'\\begin\s*\{(?:minipage|subfigure|subtable)\}|\\parbox(?![A-Za-z@])',mask[end:inner_end]):
                            if re.search(r'\\caption(?![A-Za-z@*])',mask[end:inner_end]): counters[kind]+=1
                            replacement=body[start:after]; end=after
                        else:
                            key,record=new_record(env,subcount=0)
                            _, inner_start=opts(end,inner_end)
                            inner_start=lead_alignment(inner_start,inner_end,record)
                            replacement=wrap(key,process(inner_start,inner_end,record,record)); end=after
                    else:
                        options,i=opts(end,inner_end); width,i=args(i,inner_end,'{','}')
                        if width is not None:
                            key,record=new_record(env,**cell_data(env,options,width)); is_cell=True
                            i=lead_alignment(i,inner_end,record)
                            replacement=wrap(key,process(i,inner_end,record,parent_float)); end=after
            elif raw == r'\parbox':
                options,i=opts(end,b); width,i=args(i,b,'{','}')
                if width is not None:
                    i=skip(i,b)
                    after=_parse_balanced_region(mask,i,'{','}') if i<b else None
                    if after is not None and after<=b:
                        key,record=new_record('parbox',**cell_data('parbox',options,width)); is_cell=True
                        j=lead_alignment(i+1,after-1,record)
                        replacement=wrap(key,process(j,after-1,record,parent_float)); end=after
            elif raw.startswith(r'\caption') and ctx and (ctx['kind'] in _LAYOUT_FLOATS|{'subfigure','subtable'} or (ctx['kind'] in {'minipage','parbox'} and (parent_float is not None or raw.startswith(r'\captionof')))):
                caption_kind=None
                if raw.startswith(r'\captionof'):
                    caption_kind,i=args(end,b,'{','}')
                    if caption_kind not in ('figure','table'):
                        out.append(body[cursor:m.end()]); cursor=m.end(); previous_cell=False; continue
                    end=i
                elif ctx['kind'] in {'minipage','parbox'} and parent_float is not None:
                    caption_kind=parent_float['kind'].rstrip('*')
                _,i=args(end,b,'[',']'); i=skip(i,b)
                value,after=args(i,b,'{','}')
                if value is not None:
                    label,end=label_after(after,b)
                    # Also accept \label inside the caption argument.
                    inside=re.search(r'\\label\s*\{([^{}\n]+)\}',value)
                    if inside:
                        label=label or inside.group(1)
                        value=value[:inside.start()]+value[inside.end():]
                    if not raw.endswith('*'):
                        if caption_kind is not None and ctx['kind'] in {'minipage','parbox'}:
                            counters[caption_kind]+=1
                            ctx.update(number=str(counters[caption_kind]),caption_kind=caption_kind)
                        elif ctx['kind'] in _LAYOUT_FLOATS:
                            set_float_number(ctx)
                        elif parent_float is not None:
                            parent_number=set_float_number(parent_float)
                            parent_float['subcount']+=1
                            n=parent_float['subcount']
                            letter=chr(96+n) if n<=26 else str(n)
                            ctx.update(number=parent_number+letter, subnumber=letter)
                        if label: ctx['label']=label
                    key,record=new_record('caption', owner=ctx, starred=raw.endswith('*'))
                    replacement=wrap(key,value)
            if replacement is None:
                out.append(body[cursor:m.end()]); cursor=m.end(); previous_cell=False; continue
            gap=body[cursor:start]
            join=gap_info(gap) if previous_cell and is_cell else None
            if join is not None:
                j,_=new_record('join', mode=join[0], width=join[1])
                out.append('\n\n'+marker(j,'J')+'\n\n')
            else: out.append(gap)
            out.append(replacement); cursor=end; previous_cell=is_cell
        return ''.join(out)
    result=process(0,len(body))
    if warned:
        print('注意: layoutの長さを静的に解釈できません: '+', '.join(sorted(warned)),file=sys.stderr)
    return before+sep+result,records


def restore_layouts(soup: BeautifulSoup, records: dict, lang='ja') -> int:
    """Move actual Pandoc DOM nodes into flex cells, preserving their contents."""
    if not records: return 0
    found={}
    for p in list(soup.find_all('p')):
        m=_LAYOUT_TOKEN.fullmatch(p.get_text(strip=True))
        if m and m.group(1) in records:
            found[(m.group(1),m.group(2))]=p
    count=0
    # Children (including captions) are restored before their parents.
    for key,rec in reversed(list(records.items())):
        kind=rec['kind']
        if kind=='join': continue
        begin=found.get((key,'B')); end=found.get((key,'E'))
        if begin is None or end is None or begin.parent is not end.parent:
            print(f'注意: layout {kind} の開始/終了位置を復元できません。',file=sys.stderr)
            continue
        if kind=='caption':
            owner=rec['owner']; owner_kind=owner.get('caption_kind',owner['kind'])
            node=soup.new_tag('figcaption' if owner_kind.startswith(('figure','subfigure')) else 'div',attrs={'class':'blackboard-layout-caption'})
            if not rec['starred'] and owner.get('number'):
                prefix=soup.new_tag('span',attrs={'class':'blackboard-layout-caption-number'})
                if owner.get('subnumber'): prefix.string='('+owner['subnumber']+') '
                else:
                    name=('図' if owner_kind.startswith('figure') else '表') if lang.startswith('ja') else ('Figure' if owner_kind.startswith('figure') else 'Table')
                    prefix.string=name+' '+owner['number']+': '
                node.append(prefix)
        elif kind in _LAYOUT_CELLS:
            node=soup.new_tag('figure' if kind=='subfigure' or rec.get('caption_kind')=='figure' else 'div',attrs={'class':f'blackboard-layout-cell blackboard-{kind}', 'data-layout-kind':kind})
            styles=['--bb-layout-width:'+rec['width'],'align-self:'+rec['align']]
            if rec.get('height'): styles+=['min-height:'+rec['height'],'--bb-layout-inner-align:'+rec.get('inner_align',rec['align'])]; node['class'].append('blackboard-layout-height')
            if rec.get('text_align'): styles.append('text-align:'+rec['text_align'])
            node['style']=';'.join(styles)
        else:
            node=soup.new_tag('figure' if kind.startswith('figure') else 'div',attrs={'class':'blackboard-layout-float blackboard-layout-'+kind.rstrip('*')})
            if rec.get('text_align'): node['style']='text-align:'+rec['text_align']
        if kind!='caption' and rec.get('number'):
            node['data-blackboard-layout-number']=rec['number']
            node['data-blackboard-layout-kind']=rec.get('caption_kind',kind.rstrip('*'))
            if rec.get('subnumber'): node['data-blackboard-subnumber']=rec['subnumber']
            if rec.get('label'): node['id']=rec['label']
        if not any(s is end for s in begin.next_siblings): continue
        while begin.next_sibling is not end:
            node.append(begin.next_sibling.extract())
        if kind=='caption':
            paragraphs=node.find_all('p',recursive=False)
            if len(paragraphs)==1: paragraphs[0].unwrap()
        end.decompose(); begin.replace_with(node); count+=kind in _LAYOUT_CELLS
    # Each explicit join describes the authored glue between adjacent cells.
    def neighbor(node,direction):
        other=getattr(node,direction)
        while isinstance(other,str) and not other.strip(): other=getattr(other,direction)
        return other
    for key,rec in records.items():
        if rec['kind']!='join': continue
        token=found.get((key,'J'))
        if token is None or token.parent is None: continue
        left=neighbor(token,'previous_sibling'); right=neighbor(token,'next_sibling')
        classes=lambda x: x.get('class',[]) if getattr(x,'name',None) else []
        if ('blackboard-layout-cell' not in classes(right) or not ({'blackboard-layout-cell','blackboard-layout-row'} & set(classes(left)))):
            token.decompose(); continue
        if 'blackboard-layout-row' in classes(left): row=left
        else:
            row=soup.new_tag('div',attrs={'class':'blackboard-layout-row'}); left.wrap(row)
        spacer=soup.new_tag('div',attrs={'class':'blackboard-layout-glue '+('blackboard-layout-fill' if rec['mode']=='fill' else 'blackboard-layout-fixed'), 'aria-hidden':'true','style':'--bb-layout-gap:'+rec['width']})
        row.append(spacer); row.append(right.extract()); token.decompose()
    # A lone cell is also constrained to its authored width.
    for cell in list(soup.select('.blackboard-layout-cell')):
        if 'blackboard-layout-row' not in cell.parent.get('class',[]):
            cell.wrap(soup.new_tag('div',attrs={'class':'blackboard-layout-row'}))
    for p in list(soup.find_all('p')):
        if _LAYOUT_TOKEN.fullmatch(p.get_text(strip=True)): p.decompose()
    return count


def apply_layout_aux_numbers(soup: BeautifulSoup, labels: dict[str,str]) -> None:
    for node in soup.select('[data-blackboard-layout-number]'):
        label=node.get('id','')
        number=labels.get(label)
        if not number: continue
        node['data-blackboard-layout-number']=number
        sub=node.get('data-blackboard-subnumber')
        if sub:
            sub=labels.get('sub@'+label) or (re.search(r'[a-z]+$',number).group() if re.search(r'[a-z]+$',number) else sub)
            node['data-blackboard-subnumber']=sub
        caption=node.find(class_='blackboard-layout-caption',recursive=False)
        prefix=caption.find(class_='blackboard-layout-caption-number') if caption else None
        if prefix:
            prefix.string='('+sub+') ' if sub else re.sub(r'\S+:\s*$',number+': ',prefix.get_text())


def convert(input_tex: Path, output_html: Path, style_path: Path, script_path: Path,
            lang: str = 'ja', verbose: bool = False, *,
            tikz_format: str = 'png', tikz_engine: str = 'lualatex',
            tikz_dpi: int = 220, tikz_cache: Path | None = None,
            project_root: Path | None = None) -> set[Path]:
    input_tex = input_tex.resolve()
    output_html = output_html.resolve()
    ensure_within_project(input_tex, project_root)
    ensure_within_project(output_html, project_root)
    tikz_format = resolve_image_format(tikz_format)
    source, input_files = expand_inputs(input_tex, project_root=project_root)
    source = strip_latex_comment_environments(source)
    cache = tikz_cache or (input_tex.parent / '.blackboard-tikz-cache')
    ensure_within_project(cache, project_root)
    source, cases_star_native = normalize_simple_cases_star(source)
    if cases_star_native:
        print(f'数式環境: cases* {cases_star_native} 件をMathML向けに変換しました。',flush=True)
    source, tikz_tokens = extract_tikz_fragments(source)
    latex_drawing_source = source  # keep package loading intact for later PDF fallbacks
    # Presentation fonts can reach 70pt while standalone TikZ uses 10pt.
    # Inline drawings therefore need a much denser raster than the legacy
    # 220dpi PDF-size rendering. This does not alter authored geometry or TeX.
    raster_dpi = max(tikz_dpi, 600) if tikz_format == 'png' else tikz_dpi
    rendered_tikz_tokens, generated_tikz, tikz_head, _, _ = render_tikz_assets(
        tikz_tokens, source, input_tex, cache, engine=tikz_engine, fmt=tikz_format, dpi=raster_dpi)
    # Only Pandoc needs local .sty static macro expansion.  TikZ must see
    # the original preamble, or duplicate \newcommand declarations may break TeX.
    source, local_styles = import_local_style_macros(source, input_tex, project_root)
    source = pandoc_operator_compatibility(source)
    input_files |= local_styles
    if re.search(r'\begin\{pspicture\}', source):
        print('注意: pspictureは未対応です。画像ファイルとして指定してください。',file=sys.stderr)
    if re.search(r'\\includegraphics(?:\[[^\]]*\])?\{[^}]+\.(?:pdf|eps)\}',source,re.I):
        print('注意: PDF/EPS画像はHTMLへそのまま埋め込めません。PNG/SVG版を準備してください。',file=sys.stderr)
    title_raw = extract_braced_command(source,'title')
    author_raw = extract_braced_command(source,'author')
    date_raw = extract_braced_command(source,'date')
    title = plain_metadata(title_raw)
    source, bib_entries, bib_files, nocited = bibliography_metadata(source, input_tex, project_root)
    source, citations, citation_order = citation_tokens(source)
    source, crossrefs = tokenize_crossrefs(source)
    equation_numbers = collect_equation_numbers(source)
    source = mark_appendix_in_source(source)
    tex, events, folds, pinboxes = replace_extensions(source)
    tex, starred_math = protect_starred_math(tex)
    tex, layouts = tokenize_layouts(tex)
    tex, ruled_tables = tokenize_ruled_tables(tex)
    math_preamble = source.split(r'\begin{document}', 1)[0]
    tex = normalize_pandoc_math(tex)
    pandoc = subprocess.run(
        [pandoc_executable(),'-f','latex','-t','html',detect_pandoc_math_option(),'--section-divs'],
        input=tex, text=True, encoding='utf-8',capture_output=True
    )
    if pandoc.returncode != 0:
        raise RuntimeError('Pandocの変換に失敗しました:\n'+pandoc.stderr)
    if verbose and pandoc.stderr.strip():
        print('Pandocからの警告:\n'+pandoc.stderr, file=sys.stderr)
    soup = BeautifulSoup(pandoc.stdout,'html.parser')
    ruled_count, ruled_warnings = restore_ruled_tables(soup, ruled_tables, math_preamble)
    if ruled_warnings:
        print('注意: 罫線付きtableの変換: '+ '; '.join(ruled_warnings[:5]),file=sys.stderr)
    restored_math = restore_starred_math(soup, starred_math, math_preamble)
    isolated_math = isolate_block_math(soup)
    unrendered = soup.select('span.math')
    if unrendered:
        for fallback in unrendered:
            fallback['class'] = list(dict.fromkeys([*fallback.get('class', []),
                                                      'blackboard-math-fallback']))
            fallback['data-display-tex'] = 'true' if 'display' in fallback.get('class', []) else 'false'
        print(f'警告: {len(unrendered)} 個の数式はPandocのMathML変換に失敗しました。'
              'HTMLでMathJaxによる再描画を試みます。', file=sys.stderr)
    rendered_tabular_math = render_unsupported_tabular_math(
        soup, latex_drawing_source, input_tex, cache, engine=tikz_engine, fmt=tikz_format, dpi=raster_dpi)
    print(f'数式環境: display math {restored_math} 件、その他の独立行 {isolated_math} 件'
          f'、TeX固有数式の画像化 {len(rendered_tabular_math)} 件', flush=True)
    layout_count = restore_layouts(soup, layouts, lang)
    if layout_count: print(f'横並びレイアウト: {layout_count} 件', flush=True)
    make_folds(soup,folds)
    make_pinboxes(soup,pinboxes)
    make_events(soup,events)
    custom_theorem_count = decorate_custom_theorems(soup, discover_theorem_environments(source))
    appendix_count = restore_appendix(soup,lang)
    section_reference_count = annotate_section_references(soup)
    theorem_number_count = number_theorems_from_structure(soup, discover_theorem_counters(source))
    equation_anchor_count = attach_equation_anchors(soup,equation_numbers)
    aux_labels = read_recent_latex_aux(input_tex)
    if aux_labels:
        apply_latex_aux_numbers(soup, aux_labels)
        apply_layout_aux_numbers(soup, aux_labels)
        print(f'相互参照: 新しいLaTeX .auxから番号 {len(aux_labels)} 件を読み込みました。', flush=True)
        input_files.add(input_tex.with_suffix('.aux'))
    crossref_count, missing_crossrefs = restore_crossrefs(
        soup, crossrefs, lang, discover_reference_name_overrides(source))
    if missing_crossrefs:
        print("警告: 参照先が見つからないラベル: " + ", ".join(missing_crossrefs), file=sys.stderr)
    footnote_count = prepare_footnotes(soup)
    bib_lookup = add_bibliography(soup, bib_entries, citation_order, nocited)
    citation_count = render_citations(soup, citations, bib_lookup)
    generated_tikz |= rendered_tabular_math
    generated_tikz |= replace_tikz_tokens_in_html(
        soup, tikz_tokens, rendered_tikz_tokens, tikz_head, cache, input_tex,
        engine=tikz_engine, fmt=tikz_format, dpi=raster_dpi)
    img_files = embed_local_images(soup,input_tex.parent, generated_tikz, project_root, raster_dpi)

    date_raw = render_today_in_metadata(date_raw, lang)
    append_rich_metadata(soup, title_raw, author_raw, date_raw)

    supported = soup.select(','.join('.'+e for e in PIN_ENVS)+',.blackboard-theorem,figure')
    labels = {block['id'] for block in supported if block.get('id')}
    unrecognized = sorted({label for kind,label in events.values() if label not in labels})
    if unrecognized:
        print('警告: 固定対象に該当するラベルが見つかりません: '+', '.join(unrecognized),file=sys.stderr)

    if not style_path.is_file():
        raise FileNotFoundError(f'CSSが見つかりません: {style_path}')
    if not script_path.is_file():
        raise FileNotFoundError(f'JavaScriptが見つかりません: {script_path}')
    mathjax_path=ROOT/'vendor'/'mathjax'/'tex-svg.js'
    if not mathjax_path.is_file():
        raise FileNotFoundError(f'オフライン数式描画ライブラリが見つかりません: {mathjax_path}')
    operator_count = normalize_mathml_large_operators(soup)
    if verbose and operator_count:
        print(f'MathML: 大型演算子 {operator_count} 件のブラウザ自動拡大を制限しました。', flush=True)
    document=wrap_html(str(soup),title,style_path.read_text(encoding='utf-8'),script_path.read_text(encoding='utf-8'),lang,mathjax_path.read_text(encoding='utf-8'))
    output_html.parent.mkdir(parents=True,exist_ok=True)
    output_html.write_text(document,encoding='utf-8')
    print(f'生成しました: {output_html} ({output_html.stat().st_size:,} bytes)')
    print(f'変換結果: 固定可能 {len(supported)} 件（独自定理 {custom_theorem_count} 件） / pinイベント {len(events)} 件 / 証明・詳細 {len(soup.select("details.fold-block"))} 件 / 相互参照 {crossref_count} 件 / 引用 {citation_count} 件 / 脚注 {footnote_count} 件 / 文献 {len(bib_lookup)} 件 / 埋込画像 {len(img_files)} 件（TikZ {len(generated_tikz)} 件）')
    svg_count = sum(1 for p in generated_tikz if p.suffix.lower() == '.svg')
    png_count = sum(1 for p in generated_tikz if p.suffix.lower() == '.png')
    if generated_tikz:
        print(f'TikZ/数式画像の最終形式: SVG {svg_count} 件 / PNG {png_count} 件（その他 {len(generated_tikz)-svg_count-png_count} 件）', flush=True)
    return input_files | set(bib_files) | (img_files - generated_tikz)


def main(argv: list[str] | None = None) -> int:
    parser=argparse.ArgumentParser(description='LaTeX原稿から一枚のスクロール型 Infinite Blackboard HTMLを生成')
    parser.add_argument('tex',type=Path,help='入力LaTeX原稿（.tex）')
    parser.add_argument('html',nargs='?',type=Path,help='出力HTML（省略すると同名 .html）')
    parser.add_argument('-o','--output',type=Path,help='出力HTMLを指定')
    parser.add_argument('--css',type=Path,default=ROOT/'style.css',help='カスタムCSS')
    parser.add_argument('--js',type=Path,default=ROOT/'controls.js',help='カスタムJavaScript')
    parser.add_argument('--lang',default='ja',help='生成HTMLの言語属性（既定 ja）')
    parser.add_argument('--watch',action='store_true',help='入力原稿・画像・CSS・JSの変更を監視して再生成')
    parser.add_argument('--verbose',action='store_true',help='Pandocの警告も表示')
    parser.add_argument('--tikz-format', choices=['png','svg'],default='png',help='TikZ図の埋め込み形式（既定 png。SVGが利用できない環境では自動的にPNGへ切替）')
    parser.add_argument('--tikz-engine', choices=['lualatex','pdflatex','xelatex'],default='lualatex',help='TikZ描画に使うLaTeX（既定 lualatex）')
    parser.add_argument('--tikz-dpi', type=int,default=220,help='TikZ PNGの基準解像度（既定 220dpi。独立図は高画素幅で描画）')
    parser.add_argument('--tikz-cache',type=Path,help='TikZ描画結果のキャッシュ先（既定 原稿隣の .blackboard-tikz-cache）')
    parser.add_argument('--project-root', type=Path, help='アクセスを許可するプロジェクトフォルダ（アプリ用）')
    args=parser.parse_args(argv)
    if args.html and args.output:
        parser.error('出力先は位置引数と -o のどちらか一方で指定してください。')
    try:
        pandoc_executable()
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if not 72 <= args.tikz_dpi <= 600:
        parser.error('--tikz-dpi は72から600の範囲で指定してください。')
    path=args.output or args.html or args.tex.with_suffix('.html')
    inputs = set()

    def generate() -> None:
        nonlocal inputs
        inputs=convert(args.tex,path,args.css,args.js,args.lang,args.verbose,
                       tikz_format=args.tikz_format,tikz_engine=args.tikz_engine,
                       tikz_dpi=args.tikz_dpi,tikz_cache=args.tikz_cache,
                       project_root=args.project_root)

    try:
        generate()
        if args.watch:
            import time
            print('監視中：原稿を保存するとHTMLを再生成します（終了: Ctrl+C）')
            def stamps() -> dict[Path,tuple[int,int]]:
                source_paths=inputs|{args.css.resolve(),args.js.resolve(),(ROOT/'vendor'/'mathjax'/'tex-svg.js').resolve()}
                return {p:(p.stat().st_mtime_ns,p.stat().st_size) for p in source_paths if p.is_file()}
            prior=stamps()
            while True:
                time.sleep(.75)
                latest=stamps()
                if latest != prior:
                    try:
                        generate()
                    except Exception as exc:
                        print(f'再生成に失敗: {exc}',file=sys.stderr)
                    prior=stamps()
    except KeyboardInterrupt:
        print('\n監視を終了しました。')
    except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError) as exc:
        print(f'変換エラー: {exc}',file=sys.stderr)
        return 1
    return 0


if __name__=='__main__':
    sys.exit(main())
