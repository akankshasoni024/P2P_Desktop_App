# utils/tags.py

def normalize_tags(input_val):
    """Return list of unique, lowercased, stripped tags from string or list."""
    if not input_val:
        return []
    if isinstance(input_val, str):
        parts = [t.strip().lower() for t in input_val.split(",")]
    else:
        parts = [str(t).strip().lower() for t in input_val]
    return sorted({p for p in parts if p})


def tags_to_str(tags):
    """Comma-separated canonical string."""
    return ",".join(normalize_tags(tags))


def tags_match(entity_tags, query_tags, require_all=True):
    """Match tags between entity and query."""
    e = set(normalize_tags(entity_tags))
    q = set(normalize_tags(query_tags))
    if not q:
        return True
    return q.issubset(e) if require_all else bool(e & q)
