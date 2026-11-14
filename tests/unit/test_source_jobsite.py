from apply import rules
def test_job_site_option_used_when_no_job_board_or_other():
    assert rules.source_answer(['Zoox Careers Page','Employee Referral','Indeed / Glassdoor','LinkedIn'],'radio') == 'Indeed / Glassdoor'
def test_literal_job_board_still_wins():
    assert rules.source_answer(['Glassdoor','Job board','Other'],'select') == 'Job board'
def test_other_beats_job_site():
    assert rules.source_answer(['Indeed','Other'],'select') == 'Other'
def test_linkedin_is_a_reasonable_last_resort():  # AGENTS.md: Job Board / Other / LinkedIn / Indeed are all fine
    assert rules.source_answer(['LinkedIn','Employee Referral'],'select') == 'LinkedIn'


def test_nothing_suitable():
    assert rules.source_answer(['Employee Referral','Career Fair'],'select') is None


def test_bad_sources_never_chosen():
    assert rules.source_answer(['Job Board - 51 Job', 'Job Board - Other', 'Other'], 'select') == 'Job Board - Other'
    assert rules.source_answer(['51 Job', 'Bosszhipin', 'LinkedIn'], 'select') == 'LinkedIn'
    assert rules.is_bad_source('104 Job Bank') and rules.is_bad_source('MOKA') and not rules.is_bad_source('LinkedIn')


def test_source_leaf_never_first_leaf_blindly():
    # NVIDIA JR2029119 was submitted as "Job Board > 51 Job" (first leaf)
    assert rules.source_leaf(['51 Job', '104 Job Bank', 'Bosszhipin', 'Indeed']) == 'Indeed'
    assert rules.source_leaf(['51 Job', 'LinkedIn', 'Other Job Board']) == 'Other Job Board'
    assert rules.source_leaf(['51 Job', 'MOKA']) is None
