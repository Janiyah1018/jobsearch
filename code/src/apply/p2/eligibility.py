"""Text-only eligibility pre-filter (runs on JD text after scraping, before any form is opened).

FORM_ANSWERS eligibility: apply unless the JD requires Master's/PhD students, U.S. person / citizenship,
security clearance, ITAR, or green card / permanent residency. Generic "no sponsorship" statements are only a
flag (the applicant answers sponsorship questions truthfully); an explicit exclusion of F-1 / CPT / OPT is ineligible.
Transcript-required jobs are PENDING (the applicant uploads transcripts himself). EEO boilerplate ("without regard to
... citizenship status") is ignored.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

ELIGIBLE, PENDING, INELIGIBLE = "eligible", "pending", "ineligible"

# (filters key, reason label, regex). The action for each key is filters [p2.eligibility].
_HARD = [
    ("us_person", "U.S. person / export-control requirement", r"\bmust be (a )?U\.?\s?S\.?\s+person|\bU\.?\s?S\.?\s+persons? (only|status (is )?required)|"
                                                 r"qualif\w+ as a U\.?\s?S\.?\s+person|\bITAR\b"),
    ("us_citizenship", "U.S. citizenship required", r"(must|required to) (be|hold) (a )?U\.?\s?S\.?\s+citizen|U\.?\s?S\.?\s+citizenship (is )?(required|mandatory)|"
                                  r"\brequires? U\.?\s?S\.?\s+citizenship|only U\.?\s?S\.?\s+citizens"),
    ("security_clearance", "security clearance", r"(active|current|obtain|eligib\w+ (for|to obtain)|ability to obtain|hold) (an? )?(\w+ )?(security )?clearance|"
                           r"\b(secret|top secret|TS/SCI)\b clearance"),
    ("green_card", "green card / permanent residency required", r"(green card|permanent resident)[^.]{0,40}(required|only|must)|must be (a )?(U\.?S\.? citizen or )?(lawful )?permanent resident"),
    ("graduate_only", "graduate-students-only", r"(master'?s|ph\.?d\.?|doctoral|graduate) (students?|candidates?) only|"
                               r"must be (currently )?(pursuing|enrolled in) (a |an )?(master|ph\.?d|graduate)|"
                               r"currently pursuing (a |an )?(master'?s|ph\.?d)[^.]{0,40}(required|only)|seeking a ph\.?d\.? (research )?intern|"
                               r"^[^.]{0,80}\b(ph\.?d|doctoral)\b[^.]{0,20}\."),
    ("f1_cpt_opt_excluded", "F-1 / CPT explicitly excluded", r"(unable|not able|cannot|can't|do not|don't|will not|won't) (to )?(sponsor|accept|support)[^.]{0,80}\b(F-?1|CPT|OPT)\b|"
                                      r"\b(F-?1|CPT|OPT)\b[^.]{0,60}(not eligible|ineligible|cannot be considered)|"
                                      r"ongoing, permanent authorization to work|"
                                      # "without requiring current or future visa sponsorship (e.g. H-1B, F-1/OPT)";
                                      # "sponsorship not available ... This includes participation in CPT, OPT, and F-1"
                                      r"\b(not|no|without|unable to|cannot)\b[^.]{0,40}sponsor\w*[^.]{0,80}(?:\.\s*)?[^.]{0,20}"
                                      r"(e\.g\.|including|includes?|such as)[^.]{0,60}\b(F-?1|OPT|CPT)\b|"
                                      r"sponsor\w*\s+(is\s+)?(not|un)\w*\s+(available|offered|provided|supported)[^.]{0,60}(?:\.\s*)?[^.]{0,20}"
                                      r"(e\.g\.|including|includes?|such as)[^.]{0,60}\b(F-?1|OPT|CPT)\b"),
]
# --- 2026-11-14 trial 2 review (P2 top 20 had 7 ineligible) -------------------------------------------------
# Export control: the role itself needs export-controlled access (Reliable Robotics: "This position requires access
# to information that is subject to U.S. export controls ... status as a U.S. person"). the applicant is a Chinese citizen on
# F-1, so an export-license-dependent offer is treated as ineligible. "may require" / generic screening is only a flag.
_EXPORT_HARD = re.compile(
    r"(?<!may )(?<!might )(?<!could )\b(requires?|required|involves?|will have) access to [^.]{0,80}?"
    r"(subject to|controlled under|governed by)[^.]{0,40}?(U\.?\s?S\.?\s+)?(export control|ITAR|EAR\b|Export Administration Regulations)|"
    r"\b(must|required to) (be able to )?(obtain|hold|qualify for).{0,40}?export (license|authori[sz]ation)|"
    r"\b(job|role|position|internship) requires (a |an )?U\.?\s?S\.?\s+(person|citizen)|"
    r"\b(open|available|limited|restricted) (only )?to U\.?\s?S\.?\s+(citizens|persons)|"
    r"U\.?\s?S\.?\s+(citizens|persons) (and|or) (lawful )?(permanent residents|green card holders)( only)?\b[^.]{0,30}(only|required|eligible)|"
    r"must (be|qualify as) (a )?U\.?\s?S\.?\s+(citizen|national|person)[^.]{0,30}(or|and) (lawful )?permanent resident|"
    r"(must|required to|ability to|able to) (be able to )?(obtain|hold|maintain|possess)( (and|or) (obtain|hold|maintain|possess))? (an? |the )?(\w+ ){0,2}(security )?clearances?\b",
    re.I)
_EXPORT_SOFT = re.compile(r"export control|\bITAR\b|U\.?\s?S\.?\s+person", re.I)

# Degree level: the applicant is an undergraduate (graduates May 2028). Only clauses that *require* current Master's / PhD
# enrollment count; "BS/MS/PhD", "Bachelor's or Master's", "PhD preferred" and "undergraduates will also be
# considered" stay eligible.
_GRAD_LEVEL = r"(?:master'?s|masters|M\.?S\.?|MSc|M\.?Eng|graduate|ph\.?\s?d\.?|doctoral|doctorate)"
_GRAD_REQ = re.compile(
    r"(?:currently |actively )?(?:enrolled|pursuing|working towards?|studying)\s+(?:in\s+|for\s+|toward\s+)?(?:a |an |your )?"
    + _GRAD_LEVEL + r"(?:\s*(?:/|or|and|,)\s*" + _GRAD_LEVEL + r")*\s*(?:degree|program|student|studies)?|"
    + _GRAD_LEVEL + r"(?:\s*(?:/|or|and|,)\s*" + _GRAD_LEVEL + r")*\s+(?:students?|candidates?)\s+(?:currently|who are|enrolled|pursuing|only)|"
    r"(?:must|required to) be (?:a )?" + _GRAD_LEVEL + r"(?:\s*(?:/|or)\s*" + _GRAD_LEVEL + r")*\s+(?:students?|candidates?)",
    re.I)
_UNDERGRAD_OK = re.compile(r"\b(undergrad\w*|bachelor'?s?|B\.?S\.?(?=[/ ,]|$)|BS/|B\.?A\.?(?=[/ ,])|B\.?Sc|BEng|college (students?|juniors?|sophomores?)|"
                           r"(rising )?(sophomores?|juniors?|seniors?)\b(?! (engineer|developer|scientist|analyst|manager)))", re.I)
_SOFT_REQ = re.compile(r"\b(preferred|a plus|bonus|nice to have|desired|ideally|strongly preferred)\b", re.I)


# "Graduated with a bachelor's degree" / "hold a BS" is a *completed*-degree requirement (Amgen Grad Intern), not an
# undergraduate-friendly signal.
_COMPLETED_BEFORE = re.compile(r"(graduated (with|from)|hold(s|ing)?|completed|earned|possess(es)?|ha(ve|s) (already )?(completed|earned|received)|"
                               r"received|conferred|already have)\s+(a |an |your )?(\w+ )?$", re.I)


def _undergrad_ok(hay: str) -> bool:
    for m in _UNDERGRAD_OK.finditer(hay):
        if not _COMPLETED_BEFORE.search(hay[max(0, m.start() - 40): m.start()]):
            return True
    return False


def _plain_quotes(t: str) -> str:
    return (t or "").replace("\u2019", "'").replace("\u2018", "'").replace("\u02bc", "'")


def degree_level_reason(title: str, jd: str) -> str:
    """Reason string when the posting only accepts current Master's / PhD students, else ''."""
    hay = _plain_quotes(f"{title or ''} . {jd or ''}")
    if _undergrad_ok(hay):
        return ""
    for m in _GRAD_REQ.finditer(hay):
        # JD bullets are flattened, so look only right around the requirement: "PhD preferred",
        # "Preferred: currently pursuing an MS" -> not a hard requirement.
        pre = re.split(r"[.;]", hay[max(0, m.start() - 40): m.start()])[-1]
        post = re.split(r"[.;,]", hay[m.end(): m.end() + 30])[0]
        if _SOFT_REQ.search(pre + " " + m.group(0) + " " + post):
            continue
        from ..applicant import load
        who = load()
        when = f"{who._month_name(who.grad_month)} {who.grad_year}"
        return (f"graduate-students-only (Master's / PhD enrollment required; "
                f"{who.legal_full} is {who.level}, graduating {when}): "
                f"\"{hay[max(0, m.start() - 40): m.end() + 60].strip()}\"")
    return ""


# Location: the applicant is on F-1 in the US; postings located only outside the US (Canada, UK, ...) are ineligible.
_CA_PROV = r"(AB|BC|ON|QC|MB|SK|NS|NB|NL|PE|PEI|YT|NT|NU)"
_CANADA_LOC = re.compile(
    r"\bcanada\b|\b(alberta|british columbia|qu[eé]bec|manitoba|saskatchewan|nova scotia|new brunswick|newfoundland|"
    r"prince edward island)\b|\bontario\b(?!\s*,\s*(CA|California)\b)|"
    r"\b(toronto|vancouver|montr[eé]al|ottawa|calgary|edmonton|mississauga|winnipeg|halifax|kitchener|burnaby|markham|"
    r"victoria,\s*BC|waterloo,\s*ON|london,\s*ON)\b|,\s*" + _CA_PROV + r"\s*(,\s*(CA|CAN|Canada))?\s*$|,\s*" + _CA_PROV + r"\s*,", re.I)
_US_STATES = ("AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|"
              "OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC")
_US_STATE_NAMES = ("Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|Illinois|"
                   "Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|"
                   "Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|"
                   "Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|"
                   "West Virginia|Wisconsin|Wyoming|District of Columbia")
_US_LOC = re.compile(r"\b(US|USA|U\.S\.A?\.?|United States|Remote|" + _US_STATE_NAMES + r")\b|,\s*(" + _US_STATES + r")\b(?!\s*,\s*(CA|CAN|Canada)\b)", re.I)
_WORK_ABROAD_JD = re.compile(
    r"(legally )?(eligible|authori[sz]ed|entitled|permitted) to work (permanently )?in (Canada|the United Kingdom|the UK|India|Germany|Ireland|"
    r"Australia|Singapore|Mexico|the EU|the European Union)\b", re.I)


# Region words in a title or location: "AI Engineer Traineeship - UK & NL", "Intern (EMEA)", "DTUK" office codes.
_NON_US_REGION = re.compile(r"\b(EMEA|APAC|LATAM|Europe|European|EU|NL|DACH|Nordics?|Benelux)\b|"
                            r"\b[A-Z]{2,4}(UK|NL)\b|\bUK\s*(&|and|/)\s*(NL|EU|Ireland)\b")


def non_us_location_reason(location: str, jd: str = "", title: str = "") -> str:
    loc = (location or "").strip()
    us = bool(loc) and bool(_US_LOC.search(re.sub(r",\s*" + _CA_PROV + r"\s*,\s*CA\b", ", Canada", loc)))
    abroad = bool(_CANADA_LOC.search(loc)) or bool(_NON_US.search(loc)) or bool(_NON_US_REGION.search(loc))
    if loc and abroad and not us:
        return f"non-US location (configured to skip non-US roles): {loc}"
    t = re.sub(r"\bNew England\b", " ", title or "", flags=re.I)
    title_us = bool(re.search(r"\b(US|USA|U\.S\.|United States|North America|NAMER)\b", t))
    # a bare "Remote" location does not make a title's region (EMEA, UK & NL) US
    us_specific = bool(loc) and bool(_US_LOC.search(re.sub(r"\bremote\b", " ", loc, flags=re.I)))
    if t and not us_specific and not title_us and (_NON_US.search(t) or _NON_US_REGION.search(t)):
        m = _NON_US.search(t) or _NON_US_REGION.search(t)
        return f"non-US role per title (configured to skip non-US roles): '{m.group(0)}' in {t!r} (location {loc or 'n/a'})"
    m = _WORK_ABROAD_JD.search(jd or "")
    if m and not us:
        return f"requires work authorization outside the US: \"{m.group(0)}\""
    return ""


# PM / program-manager internships are outside the agreed SWE / AI / Data directions (DriveWealth "AI CAP Product Manager Intern")
_NON_TECH_TITLE = re.compile(r"\bproduct manag\w*|\bprogram manag\w*|\bproject manag\w*|\bproduct owner\b|\bAPM\b|\bPM\b(?! ?\d)", re.I)
# explicit "no remote" wording must win over a bare "remote or hybrid" (Vital Lyfe: "remote or hybrid work will not be considered")
_NOT_REMOTE_JD = re.compile(
    r"remote(?: or hybrid| and hybrid|/hybrid)? (?:work )?(?:will not|won'?t|cannot|can ?not|is not|isn'?t) (?:be )?(?:considered|available|an option|possible|offered)|"
    r"\bnot (?:a )?remote\b|\bno remote\b|\b100% (?:on-?site|in[- ]office|in[- ]person)|\bfully (?:on-?site|in[- ]office|in[- ]person)", re.I)
_EEO = re.compile(r"without regard to[^.]{0,300}|regardless of[^.]{0,300}|equal (employment )?opportunity[^.]{0,400}", re.I)
_TRANSCRIPT = re.compile(r"\btranscripts?\b", re.I)
_TRANSCRIPT_OPTIONAL = re.compile(r"transcripts?[^.]{0,40}(optional|if available|not required)|(optional|if available)[^.]{0,30}transcripts?", re.I)
_NO_SPONSOR = re.compile(r"(not|unable to|cannot|won'?t|will not) (provide |offer )?(visa )?sponsor|without (the need for )?(current or future )?(visa |employer )?sponsorship", re.I)
_NON_US = re.compile(r"\b(uk|u\.k\.|england|scotland|bristol|manchester|edinburgh|amsterdam|paris|france|netherlands|canada|ontario|mississauga|toronto|vancouver|montreal|united kingdom|london|india|bangalore|bengaluru|germany|berlin|singapore|"
                     r"mexico|brazil|poland|ireland|dublin|israel|tel aviv|china|japan|tokyo|australia|sydney)\b", re.I)
_SUMMER27 = re.compile(r"summer\s*(of\s*)?2027|2027\s*summer|\b2027\b[^.]{0,40}intern|intern[^.]{0,60}\b2027\b", re.I)
_OFFCYCLE = re.compile(r"\b(fall|spring|winter|off-?cycle|co-?ops?)\b", re.I)
_SUMMER = re.compile(r"\bsummer(?:20\d{2})?\b|\bsummer[-\s]?20\d{2}", re.I)
_JAN_START = re.compile(r"\bjan(?:uary)?(?:\s*[-./]\s*|\s+)(?:20)?2\d\b|\bjan(?:uary)?\s+(?:start|intern)", re.I)
# "Software Engineer Intern (Year-Round)" (Valeo): a school-year role, not a summer internship
_YEAR_ROUND = re.compile(r"\byear[-\s]?round\b|\bpart[-\s]?time\b", re.I)
_REMOTE_LOC = re.compile(r"\bremote\b", re.I)
_REMOTE_JD = re.compile(
    r"\b(fully\s+remote|remote\s+(?:role|position|eligible|option|ok|okay)|open to remote|work from home|"
    r"this (?:role|position|internship) is remote|remote or hybrid|hybrid or remote)\b",
    re.I,
)

@dataclass
class Verdict:
    status: str
    reasons: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)


def _apply_action(v: Verdict, key: str, message: str) -> None:
    from .. import policy
    act = policy.action(key)
    if act == "ignore" or not message:
        return
    if act == "flag":
        v.flags.append(message)
    elif act == "pending":
        v.reasons.append(message)
        if v.status != INELIGIBLE:
            v.status = PENDING
    else:
        v.reasons.append(message)


def check(title: str, jd: str, location: str = "", questions: str = "", open_: bool = True) -> Verdict:
    from .. import policy
    body = _EEO.sub(" ", _plain_quotes(jd or ""))
    title = _plain_quotes(title or "")
    hay = f"{title} . {body}"
    v = Verdict(ELIGIBLE)
    if not open_:
        _apply_action(v, "closed", "posting closed / not accepting applications")
    for key, why, rx in _HARD:
        m = re.search(rx, hay, re.I)
        if m:
            _apply_action(v, key, f"{why}: \"{hay[max(0, m.start() - 50): m.end() + 50].strip()}\"")
    if policy.title_excluded(title or ""):
        v.reasons.append(f"title excluded by filters [p2.title].exclude: {title}")
    loc_reason = non_us_location_reason(location, body, title)
    if loc_reason:
        _apply_action(v, "non_us_location", loc_reason)
    if policy.action("graduate_only") != "ignore" and not any(r.startswith("graduate-students-only") for r in v.reasons):
        dl = degree_level_reason(title, body)
        if dl:
            _apply_action(v, "graduate_only", dl)
        elif _GRAD_REQ.search(f"{title} . {body}"):
            v.flags.append("Master's / PhD focused, but undergraduates or bachelor's students are also accepted")
    m = _EXPORT_HARD.search(hay)
    if m and not any(r.startswith(("U.S. person", "security clearance", "U.S. citizenship")) for r in v.reasons):
        _apply_action(v, "export_hard", f"export control / U.S. person requirement: \"{hay[max(0, m.start() - 40): m.end() + 60].strip()}\"")
    elif not m and _EXPORT_SOFT.search(body):
        _apply_action(v, "export_soft", "mentions export control / U.S. person (not a stated requirement)")
    from .. import policy
    kind = term_kind(title, body)
    mode = policy.non_summer_mode()
    if kind == "non_summer" and mode != "allow":
        cities = " or ".join(policy.non_summer_cities()) or "an allowed city"
        if mode == "remote_or_cities":
            ok, where = remote_or_allowed_city(location, body)
            if ok:
                v.flags.append(f"non-summer term allowed ({where})")
            else:
                v.reasons.append(
                    "non-summer role (co-op / off-cycle / winter / spring / fall / January start) "
                    f"is not remote or in {cities}: {location or 'location unspecified'}"
                )
        elif mode == "flag":
            v.flags.append("non-summer term (flagged, still eligible)")
        else:
            v.reasons.append(
                "non-summer role (co-op / off-cycle / winter / spring / fall / January start): "
                f"{location or 'location unspecified'}"
            )
    elif kind != "summer" and not re.search(r"summer", f"{title} {body[:6000]}", re.I):
        if policy.non_summer_mode() != "allow":
            target = policy.season_target() or "the target season"
            v.flags.append(f"no {target} mention")
    if _NO_SPONSOR.search(body):
        _apply_action(v, "no_sponsorship", "says no visa sponsorship (flag unless filters say otherwise)")
    g_status, _, g_reason = grad_year_fit(title, body)
    if g_status == INELIGIBLE:
        v.reasons.append(g_reason)
    if v.reasons:
        v.status = INELIGIBLE
        return v
    tq = f"{body} {questions}"
    if _TRANSCRIPT.search(tq) and not _TRANSCRIPT_OPTIONAL.search(tq):
        act = policy.action("transcript_required")
        msg = "transcript required (the applicant uploads it; the bot does not)"
        if act == "ignore":
            return v
        if act == "ineligible":
            v.status = INELIGIBLE
            v.reasons.append(msg)
            return v
        v.status = PENDING
        v.reasons.append(msg)
    return v



def term_kind(title: str, jd: str = "") -> str:
    """Classify the internship term: 'summer', 'non_summer', or 'unspecified'.

    A title that is clearly a summer internship (including 'Summer 2027 Internship/Co-op')
    counts as summer. Co-op / off-cycle / winter / spring / fall / January starts without
    summer are non_summer.
    """
    title_h, jd_h = title or "", jd or ""
    # Only the word "summer" marks a summer term. _SUMMER27 also matches "Intern ... 2027"
    # (e.g. "Intern - (Jan 2027)"), which is not a summer internship.
    if _SUMMER.search(title_h):
        return "summer"
    if _OFFCYCLE.search(title_h) or _JAN_START.search(title_h) or _YEAR_ROUND.search(title_h):
        return "non_summer"
    hay = jd_h[:6000]
    if _SUMMER.search(hay):
        return "summer"
    if _OFFCYCLE.search(hay) or _JAN_START.search(hay):
        return "non_summer"
    return "unspecified"


def _city_in(text: str, cities: list[str]) -> str:
    for city in cities:
        if city and re.search(re.escape(city), text or "", re.I):
            return city
    return ""


def remote_or_allowed_city(location: str, jd: str = "") -> tuple[bool, str]:
    """Non-summer roles are eligible when remote or in a city listed in filters [p2.season].non_summer_cities."""
    from .. import policy
    cities = policy.non_summer_cities()
    loc = location or ""
    if _REMOTE_LOC.search(loc):
        return True, "remote"
    hit = _city_in(loc, cities)
    if hit:
        return True, f"{hit} (onsite or hybrid)"
    head = jd or ""
    if _NOT_REMOTE_JD.search(head):  # onsite-only wording: a nearby "remote or hybrid" phrase is a negation
        hit = _city_in(head, cities)
        if hit:
            return True, f"{hit} (from JD)"
        return False, ""
    if _REMOTE_JD.search(head):
        return True, "remote (from JD)"
    hit = _city_in(head, cities)
    if hit:
        return True, f"{hit} (from JD)"
    return False, ""


# Scores and which years count come from filters [p2.grad]. These names stay for callers/tests.
GRAD_BASE = 0.6
GRAD_SOPHOMORE = 1.0
_GRAD_CTX = re.compile(
    r"(?:graduat(?:e|ing|ion|es)|class of|expected (?:to )?graduate|"
    r"graduation (?:date|year|window|by)|degree (?:by|in|before|completion))"
    r"[^.]{0,80}\b(202[6-9])\b|"
    r"\b(202[6-9])\b[^.]{0,40}(?:graduat|class of)",
    re.I,
)
_SOPHOMORE = re.compile(r"\bsophomores?(?:\s+program)?\b|rising sophomores?", re.I)
# Internship-term years ("Summer 2027 internship") must not be read as graduation years,
# including when the same sentence later says "graduation".
_TERM_YEAR = re.compile(
    r"(?:summer|fall|spring|winter|intern(?:ship)?(?:\s+program)?)\s*(?:of\s*)?\b(202[6-9])\b|"
    r"\b(202[6-9])\b\s*(?:summer|fall|spring|winter)\s+(?:intern|internship)",
    re.I,
)


def _mask_term_years(text: str) -> str:
    return _TERM_YEAR.sub(" ", text or "")


def graduation_years(title: str, jd: str) -> set[int]:
    years: set[int] = set()
    hay = _mask_term_years(f"{title or ''} . {jd or ''}")
    for m in _GRAD_CTX.finditer(hay):
        y = m.group(1) or m.group(2)
        if y:
            years.add(int(y))
    return years


def grad_year_fit(title: str, jd: str) -> tuple[str, float, str]:
    """Return (status, score, reason). Windows and scores come from filters [p2.grad].

    Internship-term mentions such as 'Summer 2027' are not treated as graduation years.
    """
    from .. import policy
    from ..applicant import load
    g = policy.grad_policy()
    accept = {int(y) for y in (g.get("accept_years") or [])}
    reject = {int(y) for y in (g.get("reject_years") or [])}
    base = float(g.get("base_score", GRAD_BASE))
    boost = float(g.get("boost_score", GRAD_SOPHOMORE))
    boost_years = {int(y) for y in (g.get("boost_years") or [])}
    who = load()
    when = f"{who._month_name(who.grad_month)} {who.grad_year}"
    years = graduation_years(title, jd)
    soph = bool(g.get("boost_if_sophomore", True)) and bool(_SOPHOMORE.search(f"{title or ''} {jd or ''}"))
    if years and accept and not (years & accept) and (years & reject):
        shown = "/".join(str(y) for y in sorted(years))
        return INELIGIBLE, 0.0, f"graduation window only accepts {shown} ({who.legal_full} graduates {when})"
    if soph or (years & boost_years):
        label = "/".join(str(y) for y in sorted(boost_years)) or "sophomore"
        return ELIGIBLE, boost, f"{label} / sophomore program"
    if years & accept:
        return ELIGIBLE, base, f"accepts {'/'.join(str(y) for y in sorted(years & accept))} graduates"
    return ELIGIBLE, base, "graduation year unspecified"


def _bind() -> None:
    global GRAD_BASE, GRAD_SOPHOMORE
    from .. import policy
    g = policy.grad_policy()
    GRAD_BASE = float(g.get("base_score", 0.6))
    GRAD_SOPHOMORE = float(g.get("boost_score", 1.0))


_bind()
