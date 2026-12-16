"""
Output normalization for poster JSON.

Constraints worth knowing:
- License normalization NEVER fuzzy-matches across version numbers
  ("CC-BY-4.0" and "CC-BY-4.1" stay distinct, even if 4.1 is a typo).
- Subject normalization is cosmetic only — no canonicalization to MeSH,
  LCSH, or other vocabularies.
"""
import re
import unicodedata
from typing import Optional

from fairly.licenses import (
    license_info as _license_info,
    normalize as _normalize_license,
    normalize_rights_entry as _fairly_rights_entry,
)


# ---------------------------------------------------------------------------
# License normalization
# ---------------------------------------------------------------------------

# The license policy has one copy, fairly.licenses (PyPI fair-ly-accurate), shared
# with poster-repo-to-json and envision-discovery. This module only adds the poster
# boilerplate that extraction picks up as "rights" text (poster templates, funding
# notes, disclaimers) on top of fairly's own junk test.


def _match_license(text: str) -> Optional[str]:
    """Return the SPDX id for `text`, or None if it is not an SPDX license."""
    canon = _normalize_license(text)
    if canon is None:
        return None
    info = _license_info(canon)
    return canon if info and info["spdx"] else None


_JUNK_PATTERNS = [
    re.compile(r"^(license|rights|copyright|null|not specified|unknown)$", re.I),
    re.compile(r"^(creative commons|creative commons license|cc-nc|cc nc)$", re.I),
    re.compile(r"^sectionTitle$|^sectionContent$", re.I),
    re.compile(r"RESEARCH POSTER PRESENTATION DESIGN", re.I),
    re.compile(r"PosterPresentations\.com", re.I),
    re.compile(r"^Copyright\s+\d{4}", re.I),
    re.compile(r"has received funding from|is funded by", re.I),
    re.compile(r"Funded by the European Union", re.I),
    re.compile(r"does not necessarily reflect", re.I),
    re.compile(r"does not necessarily represent", re.I),
    re.compile(r"Practice Abstract reflects only", re.I),
    re.compile(r"^https?://(?!creativecommons\.org)", re.I),
    re.compile(r"Retrievable, Reusable, Repeatable", re.I),
    re.compile(r"^Universiteit\b|^University\b|^SRUC\b", re.I),
    re.compile(r"collabchem\.com", re.I),
    re.compile(r"Horizon\s+(2020|Europe)", re.I),
    re.compile(r"grant\s+agreement", re.I),
    re.compile(r"innovation programme", re.I),
    re.compile(r"Environmental Protection Agency", re.I),
    re.compile(r"views expressed in this", re.I),
    re.compile(r"endorsed by|endorsement", re.I),
    re.compile(r"Deutsche Forschungsgemeinschaft", re.I),
    re.compile(r"Norwegian Financial Mechanism", re.I),
    re.compile(r"zenodo-freetoread", re.I),
    re.compile(r"National Science Foundation", re.I),
    re.compile(r"Murray.Darling Basin", re.I),
    re.compile(r"Helmholtz Association", re.I),
    re.compile(r"^@\w+$", re.I),
    re.compile(r"^Open Access$", re.I),
    re.compile(r"This (project|material|work) is supported", re.I),
    re.compile(r"based upon work supported by", re.I),
    re.compile(r"^cc-?nc$", re.I),
    re.compile(r"POSTER PRESENTATION TEMPLATE", re.I),
    re.compile(r"poster template was developed", re.I),
    re.compile(r"Forschungsgemeinschaft|Forschungsdateninfrastruktur", re.I),
    re.compile(r"Helmholtz (Alliance|Young)", re.I),
    re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"),
    re.compile(r"^Copyright\s+(©\s*)?\w", re.I),
    re.compile(r"postersession\.com", re.I),
    re.compile(r"co-?funded with taxes|state parliament", re.I),
    re.compile(r"L\s*A\s*T\s*E\s*X\s*Tik\s*Z", re.I),
    re.compile(r"Science Foundation Ireland", re.I),
]


def _is_rights_junk(text: str) -> bool:
    if not text or not text.strip():
        return True
    text = text.strip()
    if len(text) > 200:
        return True
    return any(pat.search(text) for pat in _JUNK_PATTERNS)


def normalize_rights_entry(entry):
    """Normalize one rightsList entry with the shared policy (fairly.licenses).

    A recognized license becomes a clean entry (name, SPDX id, URLs); unrecognized
    text is returned unchanged; an entry that is only junk, or not a dict or
    string, gives None."""
    return _fairly_rights_entry(entry)


def normalize_rights_list(rights_list) -> list:
    """Clean a whole rightsList: licenses become clean entries, poster and generic
    junk is dropped, repeats of one license are dropped."""
    if isinstance(rights_list, str):
        rights_list = [rights_list]
    if not isinstance(rights_list, list):
        return rights_list
    out, seen = [], {}
    for raw in rights_list:
        e = _fairly_rights_entry(raw)
        if e is None:
            continue
        if not e.get("rightsIdentifier") and not _license_info_known(e):
            texts = [v for k, v in e.items() if k != "lang" and isinstance(v, str) and v.strip()]
            if any(_is_rights_junk(t) for t in texts):
                continue
        key = e.get("rightsIdentifier") or e.get("rights")
        if not isinstance(key, str):
            out.append(e)               # malformed value: keep it, no dedup
            continue
        if key in seen:
            _keep_deposit_uri(seen[key], e)
            continue
        seen[key] = e
        out.append(e)
    return out


def _keep_deposit_uri(kept, repeat):
    """A repeat of a license may carry the deposit's own license URL (a legalcode
    link) where the kept entry only has the default one: keep the deposit's."""
    info = _license_info(kept.get("rightsIdentifier") or "") if kept.get("rightsIdentifier") else None
    default = info["uri"] if info else None
    uri = repeat.get("rightsUri")
    if uri and kept.get("rightsUri") == default and uri != default:
        kept["rightsUri"] = uri


def _license_info_known(entry) -> bool:
    return _normalize_license(entry.get("rights") or "") is not None


# ---------------------------------------------------------------------------
# Subject normalization
# ---------------------------------------------------------------------------


def normalize_subject_value(s: str) -> str:
    if not isinstance(s, str):
        return s
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def normalize_award_number(s: str) -> Optional[str]:
    """Cleanup for fundingReferences[].awardNumber.

    Grant codes are alphanumeric identifiers like 'OT2OD032644' or
    'GBMF3859.01'. Whitespace, surrounding punctuation, and casing drift
    cause near-duplicates downstream. We strip outer whitespace, drop
    leading/trailing punctuation, and uppercase.

    No fuzzy matching — same rule as SPDX integer-exact: numbers and
    digits in award codes are part of the identifier and must not drift.
    Returns None for empty input.
    """
    if not isinstance(s, str):
        return s
    cleaned = unicodedata.normalize("NFKC", s).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    # Strip surrounding punctuation but keep internal . - / _ which appear
    # in real codes (GBMF3859.01, NSF-AGS-1234).
    cleaned = cleaned.strip(" .,;:()[]{}\"'")
    if not cleaned:
        return None
    return cleaned.upper()


# Scheme base URL for each funderIdentifierType. Lets us populate schemeUri
# deterministically so the frontend never has to ask for it (except for
# "Other"). Values match the ones funders.py / identifiers.py already emit.
_FUNDER_SCHEME_URIS = {
    "ROR": "https://ror.org",
    "Crossref Funder ID": "https://doi.org/10.13039",
    "GRID": "https://www.grid.ac",
    "ISNI": "https://isni.org",
}

# Canonical key order for a fundingReferences entry. schemeUri belongs with the
# funder identifier fields (it describes funderIdentifier, not the award), then
# the award fields follow.
_FUNDING_KEY_ORDER = (
    "funderName", "funderIdentifier", "funderIdentifierType", "schemeUri",
    "awardTitle", "awardNumber", "awardUri",
)


def _order_funding_keys(fr: dict) -> dict:
    ordered = {k: fr[k] for k in _FUNDING_KEY_ORDER if k in fr}
    for k, v in fr.items():  # keep any unexpected keys, appended at the end
        if k not in ordered:
            ordered[k] = v
    return ordered


def normalize_funding_references(funding_refs: list) -> list:
    """Cleanup awardNumber + funderName whitespace on each entry, strip
    award/scheme URIs that are not valid URLs, derive schemeUri from the funder
    identifier type when it is missing, and order the keys so schemeUri sits
    with the funder identifier fields rather than the award fields."""
    if not isinstance(funding_refs, list):
        return funding_refs
    out = []
    for fr in funding_refs:
        if not isinstance(fr, dict):
            out.append(fr)
            continue
        if "awardNumber" in fr:
            fixed = normalize_award_number(fr["awardNumber"])
            if fixed is None:
                fr.pop("awardNumber", None)
            else:
                fr["awardNumber"] = fixed
        if "funderName" in fr and isinstance(fr["funderName"], str):
            fr["funderName"] = re.sub(
                r"\s+", " ", unicodedata.normalize("NFKC", fr["funderName"])
            ).strip()
        for uri_key in ("awardUri", "schemeUri"):
            val = fr.get(uri_key, "")
            if isinstance(val, str) and val and not val.startswith(("http://", "https://")):
                fr.pop(uri_key, None)
        # Derive schemeUri from the funder identifier type when it is missing,
        # so the frontend can drop the field unless the type is "Other".
        fit = fr.get("funderIdentifierType")
        if fr.get("funderIdentifier") and not fr.get("schemeUri") and fit in _FUNDER_SCHEME_URIS:
            fr["schemeUri"] = _FUNDER_SCHEME_URIS[fit]
        out.append(_order_funding_keys(fr))
    return out


def normalize_subjects(subjects: list) -> list:
    """Cleanup + dedupe (case-insensitive, keep first occurrence's casing)."""
    if not isinstance(subjects, list):
        return subjects
    seen = set()
    out = []
    for item in subjects:
        if isinstance(item, dict):
            val = normalize_subject_value(item.get("subject", ""))
            if not val:
                continue
            key = val.lower()
            if key in seen:
                continue
            seen.add(key)
            new_item = dict(item)
            new_item["subject"] = val
            out.append(new_item)
        elif isinstance(item, str):
            val = normalize_subject_value(item)
            if not val:
                continue
            key = val.lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(val)
        else:
            out.append(item)
    return out
