"""v0.6.1 Plan 4 Phase 12 remediation — the first-run setup dialog must fit.

The maintainer's real 1920x1080 / 100%-scaling screenshot showed the first-run
dialog cutting off its own explanatory text. The cause was structural, not
cosmetic: the two option descriptions were long single-line ``ttk.Checkbutton``
labels, and **ttk.Checkbutton has no ``wraplength`` option** — only ``ttk.Label``
and the classic ``tk`` widgets do. There was therefore nothing that could make
those strings fold, and a fixed 640-pixel window simply clipped them.

Widening the window would only have moved the cut, so the fix keeps the
checkbutton labels short and moves every long string into a real wrapped
``ttk.Label`` whose ``wraplength`` follows the window.

These are structural assertions plus one live Tk geometry check. The Tk check
skips on a headless machine rather than failing.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from act.runtime.bootstrap import optional_engines  # noqa: E402
import tk_gate  # noqa: E402
import source_probe  # noqa: E402

SRC = source_probe.bootstrap_source()
REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def _run_with_gui_source() -> str:
    tree = ast.parse(SRC)
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "run_with_gui")
    return ast.get_source_segment(SRC, fn)


# --------------------------------------------------------------------------- #
# A. Structural — nothing long may live on an unwrappable widget
# --------------------------------------------------------------------------- #
def test_no_checkbutton_carries_an_unwrappable_paragraph():
    """The exact defect: a >90-character label on a widget that cannot wrap."""
    body = _run_with_gui_source()
    tree = ast.parse(body.strip())
    offenders: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "attr", None)
        if name != "Checkbutton":
            continue
        for kw in node.keywords:
            if kw.arg == "text" and isinstance(kw.value, ast.Constant):
                if len(kw.value.value) > 90:
                    offenders.append(kw.value.value)
    assert not offenders, (
        "ttk.Checkbutton cannot wrap; move this text to a wrapped ttk.Label: "
        f"{offenders}")


def test_the_dialog_wraps_its_long_labels_responsively():
    body = _run_with_gui_source()
    assert "wraplength" in body
    assert "<Configure>" in body


def test_every_option_description_lives_on_a_wrapped_label():
    """v0.7.0: four choices, each a short checkbutton plus a wrapped description (never on the checkbutton)."""
    body = _run_with_gui_source()
    assert "for component, label, _default, note in optional_engines.OPTIONAL_CHOICES" in body
    assert "_wrapped.append(_note)" in body
    assert all(len(label) <= 90 for _c, label, _d, _n in optional_engines.OPTIONAL_CHOICES)


def test_the_action_buttons_are_still_present():
    body = _run_with_gui_source()
    assert "Begin Setup" in body
    assert "Cancel" in body


def test_only_kokoro_is_checked_by_default():
    # v0.8.0 Phase 3: OmniVoice is appended last, unchecked; the earlier choices keep their order and defaults
    # (Windows). macOS P4C: a Mac's two choices keep Kokoro checked and OmniVoice unchecked. v0.9.0 P01-C: the two
    # Qwen3 choices were removed with the engine, and P01-D Chatterbox Turbo's.
    assert [(c, d) for c, _l, d, _n in optional_engines.optional_choices_for("win32")] == [("kokoro", True), ("omnivoice", False)]
    assert [(c, d) for c, _l, d, _n in optional_engines.optional_choices_for("darwin")] == [("kokoro", True), ("omnivoice", False)]


@pytest.mark.parametrize("platform", ["win32", "darwin"])
def test_no_first_run_choice_names_or_mentions_a_retired_engine(platform):
    """v0.9.0 P01-C / P01-D: the wizard offers exactly Kokoro (checked) and OmniVoice on Windows and on a Mac; no
    choice, label or description names the retired Qwen3 or Chatterbox Turbo components."""
    from act.runtime import engine_policy

    choices = optional_engines.optional_choices_for(platform)
    expected = ["kokoro", "omnivoice"]
    assert [c for c, *_rest in choices] == expected
    assert [d for _c, _l, d, _n in choices] == [c == "kokoro" for c in expected]
    assert not [c for c, *_rest in choices if c in engine_policy.RETIRED_COMPONENT_ENGINES]
    assert not [text for _c, label, _d, note in choices for text in (label, note)
                if "qwen" in text.lower() or "chatterbox" in text.lower()]


def test_the_window_is_not_merely_made_enormous():
    """A fixed-size sledgehammer would not survive a smaller display."""
    body = _run_with_gui_source()
    geometry = next(line for line in body.splitlines() if "root.geometry(" in line)
    width, height = (int(v) for v in
                     geometry.split('"')[1].split("x"))
    assert width <= 900 and height <= 760, (width, height)


# --------------------------------------------------------------------------- #
# B. Live Tk — the text actually fits at the shipped size
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def tk_root():
    """One live root for this module, which is what every other GUI module does.

    It was function-scoped, so each live-Tk test built and tore down its own
    Tcl interpreter. Inside a pytest process that is not free: creating a
    root, destroying it and creating another fails outright -- measured 5/5
    at Phase 10 HEAD, deterministically, with the launcher and Phase 11
    nowhere in it. Outside pytest the same churn is harmless, which is why it
    only ever showed up as a 'flaky' GUI gate.

    Nothing about the coverage changes. The two tests below still run against
    a real Tk, still fail loudly if one cannot be opened, and each destroys
    the widgets it made so neither can see the other's.
    """
    tk = pytest.importorskip("tkinter")
    yield from tk_gate.tk_root_session(tk)


def test_a_wrapped_label_reports_a_height_greater_than_one_line(tk_root):
    """Proof the wrap mechanism works on this Tk, not just in the source text."""
    from tkinter import ttk

    frame = ttk.Frame(tk_root)
    try:
        frame.pack(fill="both", expand=True)
        long_text = ("Optional — leave this unchecked unless you plan to use the "
                     "cloned voices; the model downloads on first use instead.")
        unwrapped = ttk.Label(frame, text=long_text)
        wrapped = ttk.Label(frame, text=long_text, wraplength=400, justify="left")
        unwrapped.pack()
        wrapped.pack()
        tk_root.update_idletasks()

        assert unwrapped.winfo_reqwidth() > 400, "fixture text is not long enough"
        assert wrapped.winfo_reqwidth() <= 420
        assert wrapped.winfo_reqheight() > unwrapped.winfo_reqheight()
    finally:
        # The root outlives this test now, so this test cleans up after itself.
        frame.destroy()


def test_checkbutton_really_has_no_wraplength_option(tk_root):
    """Pins the reason for the fix, so nobody 'simplifies' it back."""
    from tkinter import ttk

    check = ttk.Checkbutton(tk_root, text="x")
    try:
        assert "wraplength" not in check.keys()
    finally:
        check.destroy()
