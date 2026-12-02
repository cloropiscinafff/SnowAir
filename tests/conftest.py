import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_core():
    """A fresh copy of src/snowair.py (tests patch its functions)."""
    mod = load('snowair', os.path.join(SRC, 'snowair.py'))
    sys.modules['snowair'] = mod
    return mod
