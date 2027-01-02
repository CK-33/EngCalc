---
name: norma-audit-nbr
description: Audit ABNT NBR technical standards PDFs (such as NBR 5410 and NBR 14039) against engineering calculation code, FastAPI audit contracts, and UI parameters. Verifies exact edition, clauses, tables, and footnotes, flags unstandardized cases or missing constraints, maps findings to EngCalc normative states, and outputs traceable audit tables with zero invented values.
---
# Norma Audit NBR

Use this skill whenever validating engineering formulas, lookup tables, limits, assumptions, or API/UI `audit_rows` (such as EngCalc M19a/M19b+) against an official ABNT NBR PDF or primary standard document.

## Core Rules

1. Never invent, extrapolate, or fill in normative values from memory when auditing a PDF. Every cited value must come verbatim from the attached standard.
2. Always record the exact standard identifier, edition, publication date, validity date, and errata/corrected version date.
3. Always inspect **table footnotes and item notes** ("Nota", "Nota 1", "Nota 2"). Critical exclusions and conditional limits often live in footnotes rather than the main table cell.
4. Distinguish clearly between the PDF audit classifications:
   - **Confirmado**: value, unit, and condition match the standard verbatim.
   - **Confirmado com ressalva**: value matches the base table, but a footnote, condition, or applicability limit restricts how it can be used.
   - **Divergente**: code parameter or label disagrees with the standard.
   - **Nao verificado**: parameter depends on data outside the standard (manufacturer curve, utility rule, or unstandardized case).
5. Preserve source traceability in code, API, and UI: cite item, table, and normative page number (distinguishing normative page vs PDF page when they differ).

## Mapping to EngCalc Runtime States and API (`M19+`)

When translating PDF audit findings into EngCalc code or FastAPI `audit_rows` (`verification`, `status`, `calculated_value`, `reference`, `reason`, `source`, `assumptions`):

- `Confirmado` -> `atende` (when runtime value passes the criterion).
- `Confirmado com ressalva` -> `atende_sob_premissas` (with the footnote/condition copied into `assumptions` or `reason`).
- `Divergente` (failing normative check) -> `nao_atende`.
- `Nao verificado` (outside standard, missing manufacturer curve, or `t_cc > 5.0 s`) -> `nao_verificado`.
- Numerical boundary/tolerance ambiguity -> `indeterminado` (never silently round into `atende`).
- Never leave invented clauses or default strings inside `source` or `reference`; use `None` or `"nao informado pelo nucleo"` when the underlying core object does not supply it.

## Audit Workflow

1. **Identify the Document**
   - Extract full code (e.g., `ABNT NBR 5410:2004`), title, edition, corrected version / errata date, and total normative pages.

2. **Map Code Parameters to Standard Clauses**
   - List each module/section being audited (e.g., conductor sizing, voltage drop, motor starting, short-circuit / overload protection).
   - For each constant, formula, table, and limit in code, find the exact clause/table in the PDF.

3. **Verify Values, Units, and Reference Conditions**
   - Check reference conditions (e.g., conductor material, insulation temperature, installation method, ambient temperature, number of loaded conductors, fault duration range).
   - Verify whether units and scaling factors match (e.g., `A²·s` vs `×10³ A²·s`).

4. **Check Footnotes, Exclusions, and Utility/Manufacturer Boundaries**
   - Flag any explicit note that invalidates a default value (e.g., small conductor sections not standardized for adiabatic `k`, service factor rules, duration caps, utility consultation thresholds for direct-on-line starting).

5. **Classify Status and Engineering Impact**
   - Produce a concise Markdown audit table with columns: `Módulo`, `Parâmetro / Critério`, `Valor no EngCalc`, `Referência NBR`, `Status`, `Observação / Nota`.
   - Highlight the top critical catches that change sizing results, require explicit UI warnings, or mark a check as `nao_verificado`.
   - List exact string replacements for any `"a confirmar na norma"` placeholders in code, docs, or UI guides.

## Output Rules

- Write explanations and UI-facing note recommendations in Portuguese (PT-BR).
- Keep code identifiers verbatim when referencing Python modules or dictionary keys.
- Never claim a calculation is unconditionally compliant when a footnote, unstandardized range, or external manufacturer curve applies; recommend `atende_sob_premissas` or `nao_verificado` with an explicit reason string.
