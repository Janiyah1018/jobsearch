<!-- HISTORY: previous-operator record, not live configuration. -->
# Unattended apply — per-platform acceptance, batches 2–3 (as of 2026-11-10)

| Platform | Tried | Submitted (confirmation seen) | Pending for Ryan | Not submitted | Verdict |
|---|---|---|---|---|---|
| Greenhouse | 7 | 7: Figma SWE, Figma DE, Scale, MongoDB, Point72, Garda, Nex (Nex on 2nd run after Ryan picked the discipline) | 0 | 0 | Ready for unattended use |
| Ashby | 9 | 6: Notion (2nd try), Amplify, Mercor, DriveWealth, Patreon; Rivian (Ryan, host mode) | 3: Ramp (transcript, Ryan skipped), Armadin (transcript), UiPath (AI-notetaker consent) | 0 | Ready; pending rules work as intended |
| Lever | 3 | 0 | 0 | 3: Tinder, FUTO (hCaptcha after Submit), Zoox ("error verifying your application" even when Ryan clicked Submit himself) | Not usable unattended: Lever's bot check rejects automated sessions. Leave Lever to Ryan, or fill and stop before Submit (host mode) |
| Workday | 3 | see Workday section of the overnight report | | | Flow built 11-09; first live runs exposed tenant differences (fixed) |

Fixes made overnight (src, unit-tested on the box):
- Workday flow (`workday.py`): create account → sign in → wizard → single Submit; honeypot never filled; account screens detected
  before the progress bar; "Continue Application" drafts; renamed sections ("Work History/Relevant Experience",
  "Academic Experience"); date inputs behind display overlays; "Take Assessment" / WOTC → PENDING (may ask SSN / DOB).
- `rules.section_kind`: "Academic Experience" = education (was misread as work experience).
- Standing answers: export control (China / Guinea-Bissau), embargoed countries = No, 18 or older = Yes.
- Greenhouse source fallback: "Job board" / "Other" / an option naming job boards.
Not fixed: Lever school combobox in the project filler (Lever is blocked anyway).
