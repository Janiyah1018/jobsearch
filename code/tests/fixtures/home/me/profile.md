+++
# Fake test applicant. Not a real person. Intake ids are in code/docs/CONFIG.md.
placeholder = false

[identity] # A1 A2
legal_first = "Avery"
legal_middle = ""
legal_last = "Example"
legal_full_name = "Avery Example"
preferred_first = "Quinn"
preferred_last = "Example"
use_preferred_name = true

[contact] # A3 A4 A5 A6 A7 A9
apply_email = "avery.example@example.edu"
phone_display = "+1 555-010-0199"
city = "Springfield"
region = "IL"
country = "USA"
city_typeahead = "Springfield, IL, USA"
postal_code = ""
street = ""
linkedin = "https://www.linkedin.com/in/avery-example"
github = "https://github.com/example-applicant"
pronouns = "They/Them"

[education] # B1 B2 B3 B6 B7 B8 G6
school = "Example University"
degree = "Bachelor of Science"
in_progress = true
major_exact = "Statistics & Machine Learning"
major_fallbacks = ["Machine Learning", "Statistics", "Computer Science", "Mathematics"]
major_fallback_patterns = [
  "machine learning|\\bml\\b",
  "\\bstatistic",
  "computer science|\\bcomputing\\b|computer\\W+(and\\W+|&\\W*)?information sciences?",
  "\\bmath",
]
minor = ""
gpa = ""
gpa_policy = "if_present"
grad_year = 2028
grad_month = 5
class_standing = "Junior"
level = "undergraduate"
entries = 1

[[education.extra_years]] # B7 second resume
year = 2029
month = 6
standing = "Sophomore"

[work_auth] # C1 C3 C5 C6 C7 C8
citizenship_countries = ["Canada"]
citizenship_answer = "Canada, citizen"
residency_countries = ["Mexico"]
residency_answer = "Mexico, permanent resident since 2019"
own_country_patterns = ["\\bcanada\\b", "\\bmexico\\b"]
work_authorized = "yes"
work_authorized_unrestricted = "yes"
sponsorship = "future"
cpt_for_internship = "yes"
cpt_already_approved = "no"
visa_status = "F-1"
stem_opt_extension = "yes"
embargoed_country = "no"
us_citizen = "no"
age_18_or_older = "yes"
never_fill_ssn_dob = true

[experience] # D1 D2 D3
current_company = "Example Studio"
current_title = "Research Assistant"
forbidden_patterns = ["sideproject", "toy agent"]

[[experience.entries]]
company = "Northwind Audit"
short = "Northwind"
title = "Audit Intern"
location = "Harbor City, CA, USA"
start = "2026-07"
end = "2026-09"
current = false

[[experience.entries]]
company = "Contoso Securities"
short = "Contoso Securities"
title = "Research Intern"
location = "Harbor City, CA, USA"
start = "2026-06"
end = "2026-07"
current = false

[[experience.entries]]
company = "Example Studio"
short = "Example Studio"
title = "Research Assistant"
location = "Springfield, IL, USA"
start = "2026-01"
end = ""
current = true
+++

# Avery Example

This narrative is the fact base the model may quote. It is fiction, for tests.

Summer 2027 availability: May 1, 2027 – August 14, 2027.

Example University, B.S. Statistics & Machine Learning, expected May 2028.
Current role: Research Assistant at Example Studio, Springfield, IL.
Past internships: Northwind Audit and Contoso Securities.
GitHub: https://github.com/example-applicant
