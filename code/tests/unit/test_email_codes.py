from apply.email_codes import extract_code

GH = ("Copy and paste this code into the security code field on your application: \n\n Xk3fP9qL \n\n"
      "After you enter the code, resubmit your application.")


def test_greenhouse_code():
    assert extract_code(GH, 8) == "Xk3fP9qL"


def test_numeric_code_and_no_code():
    assert extract_code("Your verification code is 482913.", 6) == "482913"
    assert extract_code("Please fill in the security code field when asked.", 8) is None
