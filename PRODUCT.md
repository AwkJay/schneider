# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

static HTML/CSS, single file (delegated: explicit user instruction — one self-contained index.html, inline CSS, no JS, no build tooling)

## Users

[Inferred from brief, not confirmed by interview — no answer mechanism available in this run; substitution disclosed.] Hackathon judges and reviewers for the Yuva Yodha Energy Tech Hackathon 2026 (Challenge 03: Grid Reliability and Renewable Intermittency), reading a one-page idea-submission site alongside the team's DOCX write-up, deciding whether the entry advances. Secondary audience: the team itself, sharing the link informally before the 4 Oct 2026 deadline.

## Product Purpose

Feeder Flex is a neighbourhood-scale controller for one distribution feeder (11 kV/415 V, ~150 households) that forecasts the evening supply gap, honours a DISCOM feeder-import limit, dispatches one shared battery, sheds flexible load by priority, and enforces a fairness rule above the optimiser: every household gets at least 95% of its critical load daily, financed from other members' flexible load. This page exists to make the entry's central, checkable claim legible fast: an un-governed shared battery redistributes darkness onto the poorest household; a fairness-ledger rule fixes that at zero cost in total energy served.

## Positioning

The contribution is the entitlement/constraint layer above the dispatch optimiser (the fairness ledger, a per-day 95% critical-load floor), not the optimiser itself. Value-of-lost-load is attached to load type, never income, so the objective function is neutral — the entitlement rule, not the LP, decides who gets served. No competing product (EcoStruxure Microgrid Advisor/Operation, EU collective self-consumption schemes, MSKVY 2.0, off-grid Melghat micro-grid) applies a critical-load floor to a shared feeder-scale battery under scarcity.

## Operating Context

Source of truth for every claim and number on this page: the team's own idea-submission write-up (already reviewed in full for this build; not re-summarized here). The page embeds four pre-generated figures (fig1_minutes, fig2_capsweep, fig3_architecture, fig4_wireframes) referenced at `../fig/*.png`, 6.6in wide, 220dpi, light background, produced by a separate figure-generation script the page does not control.

## Capabilities and Constraints

- Single HTML file, all CSS inline, no JavaScript, no external assets besides a Google Fonts stylesheet link and the four local figure images.
- Must render correctly at 400px width (mobile) and at ~1280px (desktop/judge laptop).
- No Schneider Electric branding, logos, or colours (explicit constraint — Schneider is the hackathon's naming sponsor for the EcoStruxure vocabulary referenced in the write-up, but this is the team's independent entry, not a Schneider-branded artifact).
- Every number, claim, and quoted phrase must trace to the source write-up; no invented testimonials, partners, logos, or statistics. The phrase "first in India" is explicitly forbidden; the source's own phrasing ("no Indian shared-battery entitlement scheme was identified in our research") is used instead.
- Team identity is genuinely unresolved at build time: "[team name]" and "[member names, institution]" are placeholders left verbatim, not invented names.

## Brand Commitments

Name: "Feeder Flex". No logo, wordmark, or existing visual identity exists yet — this page is the team's first designed artifact. No externally imposed brand system (explicitly not Schneider Electric's).

## Evidence on Hand

The full write-up text (simulation results tables, financing tables, architecture description, prior-art paragraph, "what we don't know" section) was read in full before this build and is the sole content source. Four figure PNGs exist on disk at `submission/fig/`. No other assets (no logo, no team photos, no testimonials) exist and none are fabricated.

## Product Principles

1. Read as a restrained engineering report, not a startup landing page — the credibility of the claim depends on the page not overselling it.
2. Every number on the page must be traceable to the source write-up; when in doubt, quote rather than paraphrase.
3. The fairness-ledger thesis (arithmetic redistributes light; a rule can redistribute it fairly at zero energy cost) is the one idea the page exists to land, in the first viewport.
4. State trade-offs and unknowns as plainly as results (SAIDI/SAIFI trade-off, unclosed affordability gap, five unresolved questions) — the write-up's own epistemic honesty is part of the pitch and must survive into the page.

## Accessibility & Inclusion

No project-specific requirement established beyond ordinary web accessibility (semantic headings, real `<table>` markup, sufficient contrast, readable at small viewport widths) — general good practice, not a stated user need.
