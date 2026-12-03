
import pytest

from datetime import datetime, date
from decimal import Decimal

from backend.chatbot.result_formatter import (
    convert_value,
    format_query_results,
    format_results_for_ai
)


# Sample SQL query result
SAMPLE_RESULT = {
    "success": True,
    "columns": ["Employee_ID", "Monthly_Salary_EUR"],
    "rows": [
        {
            "Employee_ID": 1,
            "Monthly_Salary_EUR": 3500
        },
        {
            "Employee_ID": 2,
            "Monthly_Salary_EUR": 4200
        }
    ],
    "row_count": 2,
    "truncated": False,
    "max_rows": 500,
    "table_name": "dataset_8d67d5f3aa4141358f021e01720a844f"
}


# 1. Test Decimal conversion
def test_decimal_conversion():
    result = convert_value(Decimal("3500.50"))

    assert result == 3500.50
    assert isinstance(result, float)


# 2. Test datetime conversion
def test_datetime_conversion():
    value = datetime(2026, 11, 30, 12, 30)

    result = convert_value(value)

    assert result == "2026-11-30T12:30:00"


# 3. Test date conversion
def test_date_conversion():
    value = date(2026, 11, 30)

    result = convert_value(value)

    assert result == "2026-11-30"


# 4. Test normal query result formatting
def test_format_query_results():
    result = format_query_results(SAMPLE_RESULT)

    assert result["success"] is True
    assert result["row_count"] == 2
    assert len(result["rows"]) == 2
    assert result["columns"] == [
        "Employee_ID",
        "Monthly_Salary_EUR"
    ]


# 5. Test empty query results
def test_empty_query_results():
    empty_result = {
        **SAMPLE_RESULT,
        "rows": [],
        "row_count": 0
    }

    result = format_query_results(empty_result)

    assert result["success"] is True
    assert result["rows"] == []
    assert result["row_count"] == 0


# 6. Test invalid input
def test_invalid_query_result():
    with pytest.raises(ValueError):
        format_query_results("invalid input")


# 7. Test unsuccessful query result
def test_unsuccessful_query_result():
    invalid_result = {
        "success": False,
        "columns": [],
        "rows": []
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


# 8. Test AI-friendly formatting
def test_format_results_for_ai():
    formatted_result = format_query_results(SAMPLE_RESULT)

    result = format_results_for_ai(formatted_result)

    assert "Employee_ID" in result
    assert "Monthly_Salary_EUR" in result
    assert "3500" in result
    assert "4200" in result


# 9. Test AI formatting with empty results
def test_format_empty_results_for_ai():
    empty_result = {
        **SAMPLE_RESULT,
        "rows": [],
        "row_count": 0
    }

    formatted_result = format_query_results(empty_result)

    result = format_results_for_ai(formatted_result)

    assert "no records" in result.lower()


# 10. Test truncated results
def test_truncated_results():
    truncated_result = {
        **SAMPLE_RESULT,
        "truncated": True
    }

    formatted_result = format_query_results(truncated_result)

    result = format_results_for_ai(formatted_result)

    assert "maximum row limit" in result.lower()


# 11. Test invalid row structure
def test_invalid_row_structure():
    invalid_result = {
        **SAMPLE_RESULT,
        "rows": ["invalid row"]
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


# 12. Test NaN conversion
def test_nan_conversion():
    result = convert_value(float("nan"))

    assert result is None


# 13. Test infinity conversion
def test_infinity_conversion():
    result = convert_value(float("inf"))

    assert result is None
