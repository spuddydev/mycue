"""Every example builds and renders every tab."""

import importlib.util
from pathlib import Path

import pytest

EXAMPLES = sorted((Path(__file__).parent.parent / "examples").glob("*.py"))


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.stem)
def test_example_previews(path, monkeypatch):
    import urllib.request

    def offline(*a, **k):
        raise OSError("offline in tests")

    monkeypatch.setattr(urllib.request, "urlopen", offline)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    img = mod.build().preview(scale=1)
    assert img.width == 640 and img.height >= 52
