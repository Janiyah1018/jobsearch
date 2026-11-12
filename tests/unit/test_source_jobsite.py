from apply import rules
def test_job_site_option_used_when_no_job_board_or_other():
    assert rules.source_answer(['Zoox Careers Page','Employee Referral','Indeed / Glassdoor','LinkedIn'],'radio') == 'Indeed / Glassdoor'
def test_literal_job_board_still_wins():
    assert rules.source_answer(['Glassdoor','Job board','Other'],'select') == 'Job board'
def test_other_beats_job_site():
    assert rules.source_answer(['Indeed','Other'],'select') == 'Other'
def test_nothing_suitable():
    assert rules.source_answer(['LinkedIn','Employee Referral'],'select') is None
