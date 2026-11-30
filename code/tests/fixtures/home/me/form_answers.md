+++
# Standing answers for the fake test applicant. Intake ids: code/docs/CONFIG.md.
placeholder = false

availability_sentence = "Summer 2027 availability: May 1, 2027 – August 14, 2027." # E1
earliest_start = "May 1, 2027" # E1
internship_end = "August 14, 2027" # E1
target_season = "Summer 2027" # E1

salary_policy = "jd_then_market_then_default" # E2
hours_per_year = 2080
hours_per_month = 173.3
default_hourly = { SWE = 30, AI = 30, DATA = 25 } # E2

how_heard_prefer = [ # E3, best first; regexes matched against option text
  "job ?board",
  "\\bother\\b",
  "\\bjob (site|website|posting site)|\\bindeed\\b|glassdoor|ziprecruiter|online job",
  "\\blinked ?in\\b",
]
how_heard_leaf = [
  "\\bother\\b|^\\s*job ?board\\s*$",
  "\\blinked ?in\\b",
  "\\bindeed\\b",
]
how_heard_never = "\\b51\\s?-?job\\b|\\b104\\b|job ?bank|boss\\s?zhipin|boss直聘|\\bmoka\\b|zhaopin|智联|liepin|猎聘|lagou|拉勾|前程无忧" # E3

sms_consent = "yes" # E4
consider_other_roles = "yes" # E5
location_multiselect = "all" # E6
location_any_option = "prefer_any" # E6
relocate_scope = "any_city" # E7 any_city | listed_cities | pending | no
relocate_yes_cities = ["Springfield"] # E7 used when relocate_scope = listed_cities
relocate_no_action = "no" # E7
relocation_assistance = "pending" # E7
postgrad_after_internship = "no" # E8
drivers_license = "no" # E9
smoker = "no" # E10
conflicts = "no" # E11
noncompete_bound = "no" # E12
willing_to_sign_nda = "yes" # E12
veteran = "not_a_veteran" # E13
hispanic_latino = "no" # E14
hispanic_allow_decline = false # E14
race = "Decline to self-identify" # E14
disability = "decline" # E15
gender = "" # E16
drug_test = "yes" # E17
background_default = "no" # E18
wotc = "no" # E19
ai_disclosure = "pending" # E20
ai_notetaker = "opt_in" # E21  (prompt and enforcer both use this; do not leave them out of sync)
ai_matching = "allow" # E21
transcript = "pending_if_required" # E22
cover_letter = "pending_if_required" # E23
dropdown_no_match = "pending" # E24
worked_here_default = "no" # E25
grad_year_missing = "pending" # E26
consent_checkboxes = "check" # E27
+++

# Standing answers (prose)

These sentences are shown to the model together with the structured block above. The structured values win if they disagree.

- Work authorization: answer the ordinary question Yes. The stricter "any employer / unlimited duration" wording is also Yes for this test applicant.
- Do not invent employers. Do not upload a transcript. Do not answer "did you use AI to fill this form?"
- Salary: use a number in the job post when there is one (the low end of a range); otherwise the hourly defaults.
- How did you hear: Job board, else Other, else Indeed / Glassdoor, else LinkedIn. Never a site in the never-list.
- Locations: multi-select every real city; single-select the posted city, else the ranked list.
- Commute / relocate / local for the summer: Yes for any work city. Relocation-assistance questions stay pending.
- Hispanic or Latino: No, and do not pick a decline option on that question.
- Veteran: only the exact "I am not a veteran" option.
- AI notetaker consent: opt in. Employer AI matching: do not opt out.
