"""Offline review prompts for specific synthetic observations. Never determine legal status."""

from __future__ import annotations

from dataclasses import dataclass

CATALOG = "2026-12-18.1"

GDPR = "https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/pdf"
CCPA = (
    "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?"
    "lawCode=CIV&sectionNum=1798.100."
)
HIPAA = "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-C"
PRIVACY_RULE = HIPAA + "/part-164/subpart-E/section-164.502"

EU_SCOPE = (
    "Check material and territorial scope and whether the data identify a person "
    "directly or indirectly (Articles 2–3 and 4(1))."
)
CA_SCOPE = (
    "Check business coverage, California residency, personal information and exemptions, "
    "including the health-data exclusions in Cal. Civ. Code § 1798.146(a)."
)


@dataclass(frozen=True)
class Provision:
    issue: str
    citation: str
    url: str
    question: str


@dataclass(frozen=True)
class ReviewTopic:
    framework: str
    scope: str
    provisions: tuple[Provision, ...]


COLLECTION = (
    ReviewTopic(
        "GDPR",
        EU_SCOPE,
        (
            Provision(
                "Transparency",
                "Article 5(1)(a)",
                GDPR + "#page=35",
                "Would people understand which additional data the request sends and why?",
            ),
            Provision(
                "Data minimization",
                "Article 5(1)(c)",
                GDPR + "#page=35",
                "Is each added field needed for this task? Could it work with less data?",
            ),
        ),
    ),
    ReviewTopic(
        "CCPA",
        CA_SCOPE,
        (
            Provision(
                "Notice at collection",
                "Cal. Civ. Code § 1798.100(a)(1)",
                CCPA,
                "At or before collection, did the notice cover this category and its purpose? "
                "A new field may belong to an already disclosed category.",
            ),
            Provision(
                "Necessity and proportionality",
                "Cal. Civ. Code § 1798.100(c)",
                CCPA,
                "Is collecting each addition reasonably necessary and proportionate for "
                "the stated purpose or another disclosed, compatible purpose?",
            ),
        ),
    ),
)

HIPAA_REVIEW = ReviewTopic(
    "HIPAA Privacy Rule",
    "A trusted rule flagged a field for review. Verify the entity, recipient, purpose and protected "
    "health information (PHI) before applying these provisions.",
    (
        Provision(
            "Covered parties and data",
            "45 CFR § 160.103",
            HIPAA + "/part-160/subpart-A/section-160.103",
            "Verify the covered entity, the recipient's role and whether the content is PHI. "
            "A marker or health-related label is insufficient.",
        ),
        Provision(
            "Permitted disclosures",
            "45 CFR § 164.502(a)",
            PRIVACY_RULE + "#p-164.502(a)",
            "If a disclosure occurred, what permission, requirement or authorization covers "
            "this recipient and purpose?",
        ),
        Provision(
            "Minimum necessary",
            "45 CFR § 164.502(b)(1)–(2)",
            PRIVACY_RULE + "#p-164.502(b)",
            "Does an exception apply, such as disclosure to a provider for treatment? "
            "If none applies, what reasonable steps limited the PHI to the minimum necessary?",
        ),
        Provision(
            "Business associate safeguards",
            "45 CFR § 164.502(e)(1)(i), (e)(2)",
            PRIVACY_RULE + "#p-164.502(e)",
            "If the recipient acts as the entity's direct business associate, where are "
            "the required written assurances that it will safeguard the PHI?",
        ),
    ),
)
