"""Report formatting helpers for desc_report."""

import difflib
import html


def _choose_best_history_entry(history: list[dict]) -> "dict | None":
    """Select best history row with holdout-aware tie breaking."""
    if not history:
        return None

    has_test = bool(history[0].get("test_results"))
    if has_test:
        return max(
            history,
            key=lambda h: (
                (h.get("test_passed") or 0),
                h.get("train_passed", h.get("passed", 0)),
                -h.get("iteration", 10**9),
            ),
        )

    return max(
        history,
        key=lambda h: (
            h.get("train_passed", h.get("passed", 0)),
            -h.get("iteration", 10**9),
        ),
    )


def _pct(n: int, d: int) -> str:
    return f"{(100.0 * n / d):.0f}%" if d else "n/a"


def _word_diff_html(original: str, best: str) -> str:
    """Return an HTML string showing a word-level diff (red del / green ins)."""
    orig_words = original.split()
    best_words = best.split()
    sm = difflib.SequenceMatcher(None, orig_words, best_words)
    parts: list[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            parts.append(html.escape(" ".join(orig_words[i1:i2])))
        elif tag == "replace":
            parts.append(f'<del>{html.escape(" ".join(orig_words[i1:i2]))}</del>')
            parts.append(f'<ins>{html.escape(" ".join(best_words[j1:j2]))}</ins>')
        elif tag == "delete":
            parts.append(f'<del>{html.escape(" ".join(orig_words[i1:i2]))}</del>')
        elif tag == "insert":
            parts.append(f'<ins>{html.escape(" ".join(best_words[j1:j2]))}</ins>')
    return " ".join(parts)
