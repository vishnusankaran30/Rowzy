"""Builds the 3D view: each part of the query is a stack, and its height shows the rows left."""
import base64
import json
from functools import lru_cache
from pathlib import Path

PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8">
<style>
  @font-face { font-family: Outfit; font-weight: 100 900; src: url(data:font/woff2;base64,__FONT__) format("woff2"); }
  html, body { margin: 0; height: 100%; overflow: hidden; background: transparent;
    font: 15px/1.4 Outfit, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; color: #f5f2ff; }
  body { display: flex; flex-direction: column; }
  #stage { flex: 1; min-height: 0; cursor: grab; }
  #stage:active { cursor: grabbing; }
  canvas { display: block; }
  ul { display: flex; flex-wrap: wrap; gap: 4px 20px; margin: 0; padding: 8px 4px; list-style: none; }
  li { display: flex; align-items: center; gap: 7px; }
  i { width: 18px; height: 11px; border-radius: 3px; box-shadow: 0 1px 2px #0005; }
</style>
<div id="stage" role="img" aria-label="3D view of the query. Each stack is one part, and its height shows the rows left."></div>
<ul>
  <li><i style="background:#f5f2ff"></i>No problem found</li>
  <li><i style="background:#ffbe4d"></i>Can be better</li>
  <li><i style="background:#b3261e"></i>Likely slow</li>
</ul>
<script id="data" type="application/json">__DATA__</script>
<script>__SCRIPT__</script>
</html>"""


@lru_cache
def font_data(name="Outfit.woff2") -> str:
    """The font file as text, because the 3D frames cannot load files of the app."""
    return base64.b64encode((Path(__file__).parent / "static" / name).read_bytes()).decode()


@lru_cache
def _script() -> str:
    return (Path(__file__).parent / "scene.bundle.js").read_text(encoding="utf-8")


def build_html(stages: list) -> str:
    # Escaping "<" stops text in a query from running as HTML or script.
    data = json.dumps(stages).replace("<", "\\u003c")
    return PAGE.replace("__FONT__", font_data()).replace("__SCRIPT__", _script()).replace("__DATA__", data)
