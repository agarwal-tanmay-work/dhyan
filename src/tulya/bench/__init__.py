"""Audit a translated benchmark: is every question still the same test in the other language?

A multiple-choice item is translated field by field: the question, then each option. Each
field can go wrong on its own, and some errors make the item impossible to answer even for a
model that knows the subject. Dhyan compares every translated item with its English original:

* `rules`   checks that need no model: options that became identical, figures that changed,
            garbled or cut text. They run on every item of a benchmark, for free.
* `meaning` checks that need Param 2 Embedding: options whose order no longer fits the answer
            key, options that mean the same although they are spelt differently, and questions
            whose meaning drifted.
* `audit`   puts both together into one verdict per item.
"""

from .items import Issue, Item, Pair
from .audit import Verdict, audit_pairs

__all__ = ["Issue", "Item", "Pair", "Verdict", "audit_pairs"]
