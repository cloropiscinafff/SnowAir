"""The app runs on the Python 2.6 that ships with Mac OS X 10.6: no newer syntax."""
import ast
import os
import subprocess

import pytest

from conftest import ROOT, SRC

FILES = ['snowair.py', 'app.py']
NEWER_MODULES = ('argparse', 'importlib', 'pathlib', 'shlex', 'typing', 'enum', 'collections')
NEWER_ATTRS = ('check_output', 'hex', 'from_bytes', 'to_bytes', 'OrderedDict', 'Counter')


@pytest.mark.parametrize('name', FILES)
def test_python26_syntax(name):
    with open(os.path.join(SRC, name)) as f:
        src = f.read()
    problems = []
    for n in ast.walk(ast.parse(src)):
        line = getattr(n, 'lineno', '?')
        if isinstance(n, (ast.Set, ast.SetComp, ast.DictComp, ast.JoinedStr, ast.Nonlocal,
                          ast.YieldFrom, ast.AsyncFunctionDef, ast.Await)):
            problems.append((line, type(n).__name__))
        if isinstance(n, ast.Starred) and not isinstance(getattr(n, 'ctx', None), ast.Load):
            problems.append((line, 'starred assignment'))
        if isinstance(n, ast.With) and len(n.items) > 1:
            problems.append((line, 'with A, B'))
        if isinstance(n, ast.FunctionDef) and n.args.kwonlyargs:
            problems.append((line, 'keyword-only arguments'))
        if isinstance(n, ast.Attribute) and n.attr in NEWER_ATTRS:
            problems.append((line, n.attr))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and \
                n.func.attr == 'format' and isinstance(n.func.value, ast.Constant) and \
                '{}' in str(n.func.value.value):
            problems.append((line, "'{}'.format needs 2.7"))
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for m in [a.name for a in n.names] + [getattr(n, 'module', '') or '']:
                if m.split('.')[0] in NEWER_MODULES:
                    problems.append((line, 'module ' + m))
    assert problems == []


def test_launcher_is_valid_sh():
    subprocess.check_call(['sh', '-n', os.path.join(SRC, 'launcher.sh')])
    assert os.access(os.path.join(SRC, 'launcher.sh'), os.X_OK)


def test_no_tabs_or_trailing_spaces():
    for name in FILES + ['launcher.sh']:
        with open(os.path.join(SRC, name)) as f:
            for i, line in enumerate(f, 1):
                assert '\t' not in line, (name, i)
                assert line.rstrip('\n') == line.rstrip(), (name, i)
