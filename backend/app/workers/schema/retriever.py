"""Lexical relevance ranking over metadata, expanded along foreign keys.
Embedding (BGE + pgvector) retrieval is not implemented in this version."""
import re

from .models import Catalog, Table


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower().replace("_", " "))
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words}


def retrieve(catalog: Catalog, query: str, previous: list[str] | None = None, limit: int = 8) -> Catalog:
    if len(catalog.tables) <= limit:
        return catalog
    wanted = _tokens(query)

    def score(table: Table) -> int:
        return (3 * len(wanted & _tokens(table.name))
                + len(wanted & _tokens(" ".join(c.name for c in table.columns)))
                + (5 if table.qualified in (previous or []) else 0))

    ranked = sorted((t for t in catalog.tables if score(t) > 0), key=score, reverse=True)[:limit]
    names = {t.qualified for t in ranked}
    related = {fk.target for t in ranked for fk in t.foreign_keys}
    extra = [t for t in catalog.tables if t.qualified in related - names]
    return Catalog(tables=(ranked + extra)[:limit])


def render(catalog: Catalog) -> str:
    lines = []
    for t in catalog.tables:
        lines.append(f"TABLE {t.qualified} ({', '.join(f'{c.name} {c.type}' for c in t.columns)})")
        if t.primary_key:
            lines.append(f"  PRIMARY KEY ({', '.join(t.primary_key)})")
        for fk in t.foreign_keys:
            lines.append(f"  FOREIGN KEY ({', '.join(fk.columns)}) REFERENCES {fk.target} ({', '.join(fk.target_columns)})")
    return "\n".join(lines)
