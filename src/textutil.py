"""Small text helpers (stdlib only, so they work without extra installs)."""
import re
import difflib

_STOP = set("the a an of and or in to by with for on at from as is are was were be been that this "
            "which via through into its their it".split())


def norm_ws(s):
    return re.sub(r"\s+", " ", s or "").strip().lower()


def ratio(a, b):
    a, b = norm_ws(a), norm_ws(b)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def _tokens(s):
    return {t for t in re.findall(r"[a-z0-9\-\+]+", norm_ws(s)) if t not in _STOP}


def jaccard(a, b):
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def text_sim(a, b):
    """Cheap lexical similarity in [0,1]. Embeddings are better for mechanisms (see evaluate.py)."""
    r = ratio(a, b)
    return max(r if r >= 0.75 else 0.0, jaccard(a, b))  # char-ratio only counts when near-identical


def evidence_verified(evidence, abstract, min_frac=0.85):
    """True if the evidence sentence is (almost) a verbatim span of the abstract.
    Uses the longest contiguous matching block, so paraphrases/hallucinations fail."""
    ev, ab = norm_ws(evidence), norm_ws(abstract)
    if not ev or not ab:
        return False
    if ev in ab:
        return True
    sm = difflib.SequenceMatcher(None, ab, ev, autojunk=False)
    m = sm.find_longest_match(0, len(ab), 0, len(ev))
    return (m.size / len(ev)) >= min_frac
