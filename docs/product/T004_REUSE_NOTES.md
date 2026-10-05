# T-004 reuse-first notes — speculative UI shell

Status: research/adoption notes for speculative T-004 work. This does not grant dependency installs or task verification.

## GitHub sweep performed

### satnaing/shadcn-admin
- Repository: `satnaing/shadcn-admin`
- Licence: MIT
- Why useful: React + Vite + TypeScript admin shell, explicit RTL compatibility, direction provider, responsive sidebar/table/dialog patterns.
- Adopted idea: document-level `dir` switching and a compact responsive admin-shell pattern.
- Not copied: application-specific source/components. The MEP UI in this branch is original and intentionally smaller.

### lXwalk/ui-ux-pro-max-skill-Ai-agent
- Repository: `lXwalk/ui-ux-pro-max-skill-Ai-agent`
- Licence: MIT
- Security observation: the skill's Python search engine reads local CSV data and performs local BM25 search; no network/subprocess/eval behavior was found in the reviewed `core.py`/`search.py`.
- Useful guidance selected:
  - Construction/Architecture -> minimal/project-management dashboard, blueprint/safety accents.
  - Productivity/B2B -> flat/minimal, clear hierarchy, micro-interactions.
  - Analytics dashboard -> clarity over decoration; data-dense status presentation.
  - Accessibility -> keyboard focus, dynamic feedback, mobile breakpoints, no horizontal overflow, reduced motion.
- Decision: use as design intelligence/reference now. Do **not** activate/vendor it into `.claude/skills` inside T-004 because that path belongs to the skills/security governance; a separate vetted-skills follow-up can vendor it without mixing task ownership.

## Resulting design direction

"Precision engineering SaaS":
- dark neutral base + blueprint/trust blue;
- green/yellow/red reserved for semantic status;
- no decorative glass effects that reduce readability;
- project/stage/baseline/review state visible above the fold;
- live API failure shown explicitly rather than replaced with fake data;
- Arabic RTL and English identifiers both supported;
- responsive 320px+ and reduced-motion behavior.
