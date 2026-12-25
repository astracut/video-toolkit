"""Builds and validates the film's own mod: python -X utf8 voice_mod.py WORK/mods"""
import importlib.util, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); s = importlib.util.spec_from_file_location("build", os.path.join(HERE, "..", "..", "assets", "mods", "build.py"))
b = importlib.util.module_from_spec(s); s.loader.exec_module(b); b.SRC, b.OUT = HERE, os.path.abspath(sys.argv[1])
b.build("lumen.film.voice"); sys.exit(0 if b.check(["lumen.film.voice"], b.find_exe()) else 1)
