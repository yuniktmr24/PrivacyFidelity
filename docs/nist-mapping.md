# Candidate NIST crosswalk

Status: PROPOSED partial mappings, inspected 2026-11-25; no independent reviewer. These are evidence associations, not compliance, control satisfaction, certification, endorsement or adoption.

## Versioned primary source

[NIST SP 800-53A Revision 5, January 2022 PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53Ar5.pdf), Chapter Four, PT family. Pin this edition. The [official publication page](https://csrc.nist.gov/pubs/sp/800/53/a/r5/final), planning note dated August 27, 2025, identifies a newer Release 5.2.0; migration has not been reviewed here.

| Candidate | Exact objective and location | Possible evidence contribution | Gaps and applicability |
| --- | --- | --- | --- |
| PT-04 Consent | PT-04; printed p.417, PDF page 428 (zero-based 427); PT-04_ODP is separately specified there | Phase-tagged cookies and confirmed UI choices can support examination/testing of a selected consent mechanism | Synthetic cookies are not real PII; organization-defined mechanisms, informed decision-making, actual collection and all processing remain outside this demo |
| PT-05 Privacy Notice | PT-05d.; printed p.419, PDF page 430 (zero-based 429) | Grounded policy text preserves a declared advertising purpose for human notice review | Does not assess purpose completeness, legal authority, readability, delivery or actual processing purpose; no claim that the notice control passes |

PT-04-Examine and PT-04-Test occur on printed p.417. PT-05-Examine is on p.419; PT-05-Test on p.420. They are assessment methods, not additional objective IDs. PT-05a.[01] concerns initial notice availability; this slice does not measure that objective. PT-04(03) revocation is outside the initial three arms.

## Privacy Framework relationship

[NIST_MAPPING.md](../NIST_MAPPING.md) holds the candidate Privacy Framework outcomes, now pinned to Privacy Framework 1.1 (CSWP 40, December 8, 2026); the mapped identifiers are unchanged from 1.0. Keep its version explicit. Current cookie evidence may support human risk identification under ID.RA-P3, but cannot establish adverse effects or organization-wide risk assessment. Do not attach broader inventory, withdrawal or continuous-monitoring outcomes as completed functionality.

A practitioner must determine whether an application processes personal information, the relevant individuals and purposes, organizational scope, parameter values, additional assessment methods, adverse consequences and follow-up. An advertising cookie before the fixture's required consent demonstrates a synthetic mismatch only.

Change log: 2026-11-25 verified objective spelling and source locations; narrowed associations to this fixed slice. 2026-12-15 pointed the Privacy Framework relationship at the 1.1 mapping.

Unresolved: reviewer validation, newer catalog migration, organization-defined parameters, and evidence for notice delivery and broader consent workflows.
