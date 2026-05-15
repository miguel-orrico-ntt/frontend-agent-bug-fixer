"""Report sub-package — HTML generation helpers."""

from scripts.report.formatting import _choose_best_history_entry, _pct, _word_diff_html
from scripts.report.review import generate_eval_review_html

__all__ = [
    "_choose_best_history_entry",
    "_pct",
    "_word_diff_html",
    "generate_eval_review_html",
]
