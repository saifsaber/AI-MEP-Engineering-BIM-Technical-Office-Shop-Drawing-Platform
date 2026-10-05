# ADR-0003 — Modular monolith with isolated workers

- **Status:** Proposed
- **Plan refs:** pp.18, 20–23, 111

## Decision
Start with one deployable API (modular monolith) with explicit module boundaries ([MODULES.md](../architecture/MODULES.md)).
Run CAD/native, geometry, calculation, export and AI calls as isolated, resource-limited workers fed by a persisted job
ledger and outbox. Modules talk through typed application services and versioned events, never by writing into each
other's tables or a native model.

## Consequences
- Simple local development and transactions, with the option to extract services later based on measured load and trust boundaries.
- Native Windows/Revit workers can be added without changing the domain.
- No single transaction spans the platform DB and a Revit file: use operation journals, receipts and reconciliation (plan p.37).
