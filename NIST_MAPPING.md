# Candidate NIST Privacy Framework mapping

Status: PROPOSED mapping; not a completed implementation or certification. Pinned to NIST Privacy Framework 1.1, published as [NIST CSWP 40](https://doi.org/10.6028/NIST.CSWP.40) on December 8, 2026 ([PDF](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.40.pdf)). The Core was inspected for these Subcategories on 2026-12-15; page numbers are the PDF's as retrieved and should be rechecked against the printed folios before submission.

| Outcome (PF 1.1) | Location in CSWP 40 | Proposed evidence | Limitation |
| --- | --- | --- | --- |
| ID.IM-P4 / P6 / P8 | p. 25, Inventory and Mapping | Browser-observed actions, synthetic data categories and destination links | Partial inventory; no server-side visibility or inferred owner identity |
| ID.RA-P3 | p. 26, Risk Assessment | Evidence-linked potential inconsistencies for review | Human analysis needed to establish problems for individuals; the tool does not monitor them over time |
| CT.PO-P1 | p. 30, Data Processing Policies, Processes, and Procedures | Before-consent and after-consent observations from the synthetic consent demo | Supports assessment; does not establish organization-wide authorization policies |
| GV.MT-P1 | p. 29, Monitoring and Review | Versioned regression reports (planned) | Planned; not continuous re-evaluation today |

## Migration from Privacy Framework 1.0

The four Subcategories above keep the same identifiers in 1.1. The CSWP 40 Core numbers Inventory and Mapping, Data Processing Policies, and Monitoring and Review sequentially without gaps. In Risk Assessment, ID.RA-P2 is withdrawn in 1.1; this mapping never used it. The 1.0 mapping (Privacy Framework 1.0, January 16, 2020, inspected 2026-11-25) used the same four outcomes.

Not mapped, for reviewer consideration: CT.PO-P3 (policies, processes and procedures for enabling individuals' data processing preferences and requests) may fit consent-choice evidence more closely than CT.PO-P1. It is not added here without human review.

The tool supplies evidence relevant to selected outcomes; it does not achieve any outcome for an organization. A Collaboration Space contribution is a separate pathway from the Privacy Framework Resource Repository. No NIST endorsement is implied.

Change record: 2026-11-25 initial mapping against Privacy Framework 1.0. 2026-12-15 re-pinned to Privacy Framework 1.1 (CSWP 40 final) after confirming the mapped identifiers are unchanged; withdrawal-observation evidence removed from CT.PO-P1 because withdrawal is not in the 0.6.0 release.

Unresolved: reviewer validation of mappings, printed-folio check, implemented evidence coverage and organizational risk context.
