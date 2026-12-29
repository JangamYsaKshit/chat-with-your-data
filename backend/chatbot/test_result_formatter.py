
import math
import pytest

from datetime import datetime, date
from decimal import Decimal

from backend.chatbot.result_formatter import (
    convert_value,
    format_query_results,
    format_results_for_ai
)


# ============================================================
# TEST DATA
# ============================================================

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


def make_formatted_result(**overrides):
    """Create a formatted result with optional field overrides."""

    result = format_query_results(SAMPLE_RESULT)
    result.update(overrides)

    return result


# ============================================================
# 1. CONVERT VALUE TESTS
# ============================================================

def test_decimal_conversion():
    result = convert_value(Decimal("3500.50"))

    assert result == 3500.50
    assert isinstance(result, float)


def test_datetime_conversion():
    value = datetime(2026, 11, 30, 12, 30)

    result = convert_value(value)

    assert result == "2026-11-30T12:30:00"


def test_date_conversion():
    value = date(2026, 11, 30)

    result = convert_value(value)

    assert result == "2026-11-30"


def test_nan_conversion():
    assert convert_value(float("nan")) is None


def test_positive_infinity_conversion():
    assert convert_value(float("inf")) is None


def test_negative_infinity_conversion():
    assert convert_value(float("-inf")) is None


def test_normal_float_conversion():
    value = 1250.75

    assert convert_value(value) == value


def test_integer_conversion():
    value = 100

    assert convert_value(value) == 100
    assert isinstance(convert_value(value), int)


def test_string_conversion():
    value = "Employee"

    assert convert_value(value) == "Employee"


def test_boolean_conversion():
    assert convert_value(True) is True
    assert convert_value(False) is False


def test_none_conversion():
    assert convert_value(None) is None


def test_finite_decimal_conversion():
    result = convert_value(Decimal("1234.56"))

    assert result == 1234.56
    assert math.isfinite(result)


def test_decimal_nan_conversion():
    result = convert_value(Decimal("NaN"))

    assert result is None


def test_decimal_infinity_conversion():
    result = convert_value(Decimal("Infinity"))

    assert result is None


def test_decimal_negative_infinity_conversion():
    result = convert_value(Decimal("-Infinity"))

    assert result is None


# ============================================================
# 2. FORMAT QUERY RESULTS TESTS
# ============================================================

def test_format_query_results():
    result = format_query_results(SAMPLE_RESULT)

    assert result["success"] is True
    assert result["row_count"] == 2

    assert len(result["rows"]) == 2

    assert result["columns"] == [
        "Employee_ID",
        "Monthly_Salary_EUR"
    ]


def test_empty_query_results():
    empty_result = {
        **SAMPLE_RESULT,
        "rows": []
    }

    result = format_query_results(empty_result)

    assert result["success"] is True
    assert result["rows"] == []
    assert result["row_count"] == 0


def test_invalid_query_result():
    with pytest.raises(ValueError):
        format_query_results("invalid input")


def test_none_query_result():
    with pytest.raises(ValueError):
        format_query_results(None)


def test_unsuccessful_query_result():
    invalid_result = {
        "success": False,
        "columns": [],
        "rows": []
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


def test_missing_columns():
    invalid_result = {
        "success": True,
        "rows": []
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


def test_missing_rows():
    invalid_result = {
        "success": True,
        "columns": []
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


def test_invalid_columns_type():
    invalid_result = {
        **SAMPLE_RESULT,
        "columns": "Employee_ID"
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


def test_invalid_rows_type():
    invalid_result = {
        **SAMPLE_RESULT,
        "rows": "invalid rows"
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


def test_invalid_row_structure():
    invalid_result = {
        **SAMPLE_RESULT,
        "rows": ["invalid row"]
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


def test_multiple_invalid_rows():
    invalid_result = {
        **SAMPLE_RESULT,
        "rows": [
            {"Employee_ID": 1},
            "invalid row"
        ]
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


def test_column_names_are_converted_to_strings():
    result_data = {
        **SAMPLE_RESULT,
        "columns": [123],
        "rows": [
            {"123": "value"}
        ]
    }

    result = format_query_results(result_data)

    assert result["columns"] == ["123"]


def test_duplicate_column_names():
    invalid_result = {
        **SAMPLE_RESULT,
        "columns": ["Employee_ID", "Employee_ID"]
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


def test_empty_column_name():
    invalid_result = {
        **SAMPLE_RESULT,
        "columns": [""]
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


def test_whitespace_column_name():
    invalid_result = {
        **SAMPLE_RESULT,
        "columns": ["   "]
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


def test_missing_row_column():
    invalid_result = {
        **SAMPLE_RESULT,
        "rows": [
            {
                "Employee_ID": 1
            }
        ]
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


def test_unexpected_row_column():
    invalid_result = {
        **SAMPLE_RESULT,
        "rows": [
            {
                "Employee_ID": 1,
                "Monthly_Salary_EUR": 3500,
                "Unexpected_Column": "value"
            }
        ]
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


def test_decimal_values_are_converted():
    result_data = {
        **SAMPLE_RESULT,
        "rows": [
            {
                "Employee_ID": 1,
                "Monthly_Salary_EUR": Decimal("3500.50")
            }
        ]
    }

    result = format_query_results(result_data)

    assert result["rows"][0]["Monthly_Salary_EUR"] == 3500.50


def test_datetime_values_are_converted():
    value = datetime(2026, 12, 1, 10, 30)

    result_data = {
        **SAMPLE_RESULT,
        "rows": [
            {
                "Employee_ID": 1,
                "Monthly_Salary_EUR": value
            }
        ]
    }

    result = format_query_results(result_data)

    assert result["rows"][0]["Monthly_Salary_EUR"] == (
        "2026-12-01T10:30:00"
    )


def test_truncated_results():
    truncated_result = {
        **SAMPLE_RESULT,
        "truncated": True
    }

    result = format_query_results(truncated_result)

    assert result["truncated"] is True


def test_missing_truncated_metadata():
    result_data = {
        key: value
        for key, value in SAMPLE_RESULT.items()
        if key != "truncated"
    }

    result = format_query_results(result_data)

    assert result["truncated"] is False


def test_invalid_truncated_metadata():
    invalid_result = {
        **SAMPLE_RESULT,
        "truncated": "yes"
    }

    with pytest.raises(ValueError):
        format_query_results(invalid_result)


def test_max_rows_metadata():
    result = format_query_results(SAMPLE_RESULT)

    assert result["max_rows"] == 500


def test_table_name_metadata():
    result = format_query_results(SAMPLE_RESULT)

    assert result["table_name"] == (
        "dataset_8d67d5f3aa4141358f021e01720a844f"
    )


# ============================================================
# 3. AI-FRIENDLY FORMATTING TESTS
# ============================================================

def test_format_results_for_ai():
    formatted_result = format_query_results(SAMPLE_RESULT)

    result = format_results_for_ai(formatted_result)

    assert "Employee_ID" in result
    assert "Monthly_Salary_EUR" in result
    assert "3500" in result
    assert "4200" in result


def test_format_empty_results_for_ai():
    empty_result = {
        **SAMPLE_RESULT,
        "rows": []
    }

    formatted_result = format_query_results(empty_result)

    result = format_results_for_ai(formatted_result)

    assert "no records" in result.lower()


def test_truncated_results_for_ai():
    truncated_result = {
        **SAMPLE_RESULT,
        "truncated": True
    }

    formatted_result = format_query_results(truncated_result)

    result = format_results_for_ai(formatted_result)

    assert "maximum row limit" in result.lower()


def test_invalid_formatted_result():
    with pytest.raises(ValueError):
        format_results_for_ai("invalid input")


def test_none_formatted_result():
    with pytest.raises(ValueError):
        format_results_for_ai(None)


def test_unsuccessful_formatted_result():
    invalid_result = {
        "success": False,
        "columns": [],
        "rows": [],
        "row_count": 0
    }

    with pytest.raises(ValueError):
        format_results_for_ai(invalid_result)


def test_missing_columns_in_formatted_result():
    invalid_result = {
        "success": True,
        "rows": [],
        "row_count": 0
    }

    with pytest.raises(ValueError):
        format_results_for_ai(invalid_result)


def test_missing_rows_in_formatted_result():
    invalid_result = {
        "success": True,
        "columns": [],
        "row_count": 0
    }

    with pytest.raises(ValueError):
        format_results_for_ai(invalid_result)


def test_missing_row_count_in_formatted_result():
    invalid_result = {
        "success": True,
        "columns": [],
        "rows": []
    }

    with pytest.raises(ValueError):
        format_results_for_ai(invalid_result)


def test_invalid_row_count_type():
    invalid_result = make_formatted_result(
        row_count="two"
    )

    with pytest.raises(ValueError):
        format_results_for_ai(invalid_result)


def test_incorrect_row_count():
    invalid_result = make_formatted_result(
        row_count=100
    )

    with pytest.raises(ValueError):
        format_results_for_ai(invalid_result)


def test_invalid_columns_in_formatted_result():
    invalid_result = make_formatted_result(
        columns="Employee_ID"
    )

    with pytest.raises(ValueError):
        format_results_for_ai(invalid_result)


def test_invalid_rows_in_formatted_result():
    invalid_result = make_formatted_result(
        rows="invalid"
    )

    with pytest.raises(ValueError):
        format_results_for_ai(invalid_result)


def test_null_values_in_ai_output():
    result_data = {
        **SAMPLE_RESULT,
        "rows": [
            {
                "Employee_ID": 1,
                "Monthly_Salary_EUR": None
            }
        ]
    }

    formatted_result = format_query_results(result_data)

    result = format_results_for_ai(formatted_result)

    assert "Employee_ID" in result
    assert "Monthly_Salary_EUR" in result


def test_ai_output_contains_record_numbers():
    formatted_result = format_query_results(SAMPLE_RESULT)

    result = format_results_for_ai(formatted_result)

    assert "Record 1:" in result
    assert "Record 2:" in result


def test_ai_output_contains_column_information():
    formatted_result = format_query_results(SAMPLE_RESULT)

    result = format_results_for_ai(formatted_result)

    assert "Columns:" in result
    assert "Number of returned records: 2" in result


# ============================================================
# 4. LARGE RESULT SET TESTS
# ============================================================

def test_large_query_result_formatting():
    rows = [
        {
            "Employee_ID": index,
            "Monthly_Salary_EUR": 3000 + index
        }
        for index in range(1, 101)
    ]

    result_data = {
        **SAMPLE_RESULT,
        "rows": rows
    }

    result = format_query_results(result_data)

    assert result["row_count"] == 100
    assert len(result["rows"]) == 100


def test_large_result_ai_formatting():
    rows = [
        {
            "Employee_ID": index,
            "Monthly_Salary_EUR": 3000 + index
        }
        for index in range(1, 101)
    ]

    result_data = {
        **SAMPLE_RESULT,
        "rows": rows
    }

    formatted_result = format_query_results(result_data)

    result = format_results_for_ai(formatted_result)

    assert "Record 1:" in result
    assert "Record 100:" in result


# ============================================================
# 5. ORIGINAL INPUT IMMUTABILITY
# ============================================================

def test_format_query_results_does_not_modify_original_input():
    import copy

    original = copy.deepcopy(SAMPLE_RESULT)

    format_query_results(SAMPLE_RESULT)

    assert SAMPLE_RESULT == original


def test_ai_formatting_does_not_modify_formatted_result():
    import copy

    formatted_result = format_query_results(SAMPLE_RESULT)

    original = copy.deepcopy(formatted_result)

    format_results_for_ai(formatted_result)

    assert formatted_result == original
