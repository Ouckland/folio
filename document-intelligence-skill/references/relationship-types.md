# Relationship Types

The schema supports:

- `related_to`: general association.
- `explains`: one node explains another.
- `contradicts`: one node conflicts with another.
- `depends_on`: one node relies on another.
- `example_of`: one node illustrates another.
- `extends`: one node adds to another.
- `causes`: one node causes another.
- `includes`: one node contains another.
- `prerequisite_for`: one node should be understood before another.

Each relationship must include:

- Source and target node identifiers.
- Relationship type.
- Explicit or inferred classification.
- Explanation.
- Supporting evidence.
- Source document and location.
- Confidence value and basis.

Explicit means the source text directly states the relationship. Inferred means semantic interpretation or reasoning produced it.
