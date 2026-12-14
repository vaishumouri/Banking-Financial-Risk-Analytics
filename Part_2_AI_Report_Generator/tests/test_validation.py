import validation as val


def test_valid_workbook(validated):
    assert validated.ok and not validated.errors
    assert {s["Sheet"]: s["Records"] for s in validated.sheet_summary}["Branch_Details"] == 8


def test_wrong_file_type():
    r = val.validate_workbook("data.csv")
    assert not r.ok and ".xlsx" in r.errors[0]


def test_corrupt_file(tmp_path):
    p = tmp_path / "bad.xlsx"
    p.write_text("this is not an excel file")
    r = val.validate_workbook(str(p))
    assert not r.ok and "could not be read" in r.errors[0]


def test_missing_sheet(write_variant):
    r = val.validate_workbook(str(write_variant(drop_sheet="Branch_Details")))
    assert not r.ok and any("Missing sheet 'Branch_Details'" in e for e in r.errors) and r.data == {}


def test_missing_column_names_sheet_and_column(write_variant):
    r = val.validate_workbook(str(write_variant(drop_col=("Loan_Applications", "Loan_Amount"))))
    assert not r.ok
    assert any("Loan_Applications" in e and "Loan_Amount" in e for e in r.errors)


def test_empty_sheet(write_variant):
    r = val.validate_workbook(str(write_variant(empty_sheet="Repayment_History")))
    assert not r.ok and any("Repayment_History" in e and "empty" in e for e in r.errors)


def test_blank_required_values_are_warnings_not_errors(write_variant):
    def edit(s):
        s["Repayment_History"].loc[:4, "Amount_Paid"] = None
    r = val.validate_workbook(str(write_variant(edit=edit)))
    assert r.ok and any("blank value" in w and "Amount_Paid" in w for w in r.warnings)


def test_entirely_blank_required_column_is_error(write_variant):
    def edit(s):
        s["Loan_Applications"]["Loan_Amount"] = None
    r = val.validate_workbook(str(write_variant(edit=edit)))
    assert not r.ok and any("completely blank" in e for e in r.errors)


def test_non_numeric_text_is_coerced_with_warning(write_variant):
    def edit(s):
        s["Loan_Applications"]["Loan_Amount"] = s["Loan_Applications"]["Loan_Amount"].astype(object)
        s["Loan_Applications"].loc[0, "Loan_Amount"] = "abc"
    r = val.validate_workbook(str(write_variant(edit=edit)))
    assert r.ok and any("non-numeric" in w for w in r.warnings)


def test_sheet_and_column_name_tolerance(write_variant):
    def edit(s):
        s["Loan Applications"] = s.pop("Loan_Applications").rename(columns={"Loan_Amount": " loan_amount "})
    r = val.validate_workbook(str(write_variant(edit=edit)))
    assert r.ok, r.errors
    assert "Loan_Amount" in r.data["Loan_Applications"].columns


def test_spec_style_wrapper_raises(write_variant):
    import pytest
    with pytest.raises(val.WorkbookValidationError):
        val.load_and_validate_workbook(str(write_variant(drop_sheet="Customer_Details")))
