
import math
from datetime import date, datetime
from decimal import Decimal

import pytest

from backend.chatbot import schema_retriever


# --------------------------------------------------
# 1. Test configuration
# --------------------------------------------------

DATASET_ID = 16
USER_ID = 2

TABLE_NAME = "dataset_8d67d5f3aa4141358f021e01720a844f"

DATASET = {
    "dataset_id": DATASET_ID,
    "user_id": USER_ID,
    "dataset_name": "Customer Dataset",
    "table_name": TABLE_NAME,
    "file_type": "csv",
    "total_rows": 51,
    "total_columns": 3
}

DATASET_COLUMNS = [
    {
        "column_name": "Customer_ID",
        "data_type": "int",
        "column_position": 1,
        "missing_values": 0,
        "unique_values": 51
    },
    {
        "column_name": "Country",
        "data_type": "varchar",
        "column_position": 2,
        "missing_values": 0,
        "unique_values": 5
    },
    {
        "column_name": "Monthly_Spend_EUR",
        "data_type": "varchar",
        "column_position": 3,
        "missing_values": 1,
        "unique_values": 3
    }
]

DATASET_PROFILE = {
    "overview": {
        "actual_rows": 51,
        "total_columns": 3
    },
    "status": "success",
    "columns": [
        {
            "column_name": "Customer_ID",
            "inferred_data_type": "numeric",
            "total_rows": 51,
            "non_null_values": 51,
            "missing_values": 0,
            "unique_values": 51,
            "missing_percentage": 0,
            "numerical_statistics": {
                "min": 1,
                "max": 51,
                "mean": 26.0
            }
        },
        {
            "column_name": "Country",
            "inferred_data_type": "categorical",
            "total_rows": 51,
            "non_null_values": 51,
            "missing_values": 0,
            "unique_values": 5,
            "missing_percentage": 0,
            "top_categories": [
                {"value": "Germany", "count": 20}
            ]
        },
        {
            "column_name": "Monthly_Spend_EUR",
            "inferred_data_type": "numeric",
            "total_rows": 51,
            "non_null_values": 50,
            "missing_values": 1,
            "unique_values": 3,
            "missing_percentage": 1.96,
            "numerical_statistics": {
                "min": 9.99,
                "max": 49.99,
                "mean": 28.5
            }
        }
    ]
}


# --------------------------------------------------
# 2. Helper functions
# --------------------------------------------------

def setup_fake_dataset(monkeypatch, dataset=None, columns=None, profile=None):
    """
    Mock dataset retrieval and profiling functions.
    """

    monkeypatch.setattr(
        schema_retriever,
        "get_dataset_by_id",
        lambda dataset_id, user_id: dataset
    )

    monkeypatch.setattr(
        schema_retriever,
        "get_dataset_columns",
        lambda dataset_id, user_id: columns
    )

    monkeypatch.setattr(
        schema_retriever,
        "analyze_dataset",
        lambda dataset_id, user_id: profile
    )


# --------------------------------------------------
# 3. Table name validation
# --------------------------------------------------

def test_validate_valid_table_name():
    result = schema_retriever.validate_table_name(TABLE_NAME)

    assert result == TABLE_NAME


@pytest.mark.parametrize(
    "table_name",
    [
        None,
        "",
        "customers",
        "dataset_123",
        "dataset_" + "G" * 32,
        "dataset_" + "a" * 31,
        "dataset_" + "a" * 33,
        "dataset_" + "A" * 32,
        "dataset_" + "a" * 32 + "; DROP TABLE users"
    ]
)
def test_reject_invalid_table_name(table_name):
    with pytest.raises(ValueError, match="Invalid dataset table name"):
        schema_retriever.validate_table_name(table_name)


# --------------------------------------------------
# 4. JSON-safe value conversion
# --------------------------------------------------

def test_make_json_safe_decimal():
    result = schema_retriever.make_json_safe(
        Decimal("49.99")
    )

    assert result == 49.99
    assert isinstance(result, float)


def test_make_json_safe_datetime():
    value = datetime(2026, 12, 29, 10, 30, 0)

    result = schema_retriever.make_json_safe(value)

    assert result == "2026-12-29T10:30:00"


def test_make_json_safe_date():
    value = date(2026, 12, 29)

    result = schema_retriever.make_json_safe(value)

    assert result == "2026-12-29"


def test_make_json_safe_nested_dictionary():
    value = {
        "amount": Decimal("99.50"),
        "date": date(2026, 12, 29),
        "details": {
            "average": Decimal("25.75")
        }
    }

    result = schema_retriever.make_json_safe(value)

    assert result == {
        "amount": 99.50,
        "date": "2026-12-29",
        "details": {
            "average": 25.75
        }
    }


def test_make_json_safe_list_and_tuple():
    value = [
        Decimal("10.50"),
        (Decimal("20.50"), Decimal("30.50"))
    ]

    result = schema_retriever.make_json_safe(value)

    assert result == [
        10.50,
        [20.50, 30.50]
    ]


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        float("-inf")
    ]
)
def test_make_json_safe_non_finite_float(value):
    result = schema_retriever.make_json_safe(value)

    assert result is None


def test_make_json_safe_regular_values():
    value = {
        "name": "Germany",
        "count": 20,
        "active": True,
        "value": None
    }

    result = schema_retriever.make_json_safe(value)

    assert result == value


# --------------------------------------------------
# 5. Dataset retrieval
# --------------------------------------------------

def test_get_dataset_schema_success(monkeypatch):
    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=DATASET_COLUMNS,
        profile=DATASET_PROFILE
    )

    schema = schema_retriever.get_dataset_schema(
        DATASET_ID,
        USER_ID
    )

    assert schema["dataset_id"] == DATASET_ID
    assert schema["dataset_name"] == "Customer Dataset"
    assert schema["table_name"] == TABLE_NAME
    assert schema["file_type"] == "csv"
    assert schema["total_rows"] == 51
    assert schema["total_columns"] == 3

    assert len(schema["columns"]) == 3
    assert schema["profile_status"] == "success"


def test_get_dataset_schema_uses_correct_dataset_ids(monkeypatch):
    captured = {}

    def fake_get_dataset(dataset_id, user_id):
        captured["dataset_id"] = dataset_id
        captured["user_id"] = user_id

        return DATASET

    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=DATASET_COLUMNS,
        profile=DATASET_PROFILE
    )

    monkeypatch.setattr(
        schema_retriever,
        "get_dataset_by_id",
        fake_get_dataset
    )

    schema_retriever.get_dataset_schema(
        DATASET_ID,
        USER_ID
    )

    assert captured == {
        "dataset_id": DATASET_ID,
        "user_id": USER_ID
    }


def test_reject_unauthorized_or_missing_dataset(monkeypatch):
    setup_fake_dataset(
        monkeypatch,
        dataset=None,
        columns=DATASET_COLUMNS,
        profile=DATASET_PROFILE
    )

    with pytest.raises(
        ValueError,
        match="Dataset not found"
    ):
        schema_retriever.get_dataset_schema(
            DATASET_ID,
            USER_ID
        )


def test_reject_dataset_without_columns(monkeypatch):
    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=[],
        profile=DATASET_PROFILE
    )

    with pytest.raises(
        ValueError,
        match="No column information"
    ):
        schema_retriever.get_dataset_schema(
            DATASET_ID,
            USER_ID
        )


@pytest.mark.parametrize(
    "columns",
    [
        None,
        [],
    ]
)
def test_reject_missing_column_information(monkeypatch, columns):
    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=columns,
        profile=DATASET_PROFILE
    )

    with pytest.raises(ValueError):
        schema_retriever.get_dataset_schema(
            DATASET_ID,
            USER_ID
        )


def test_reject_invalid_dataset_table_name_in_schema(monkeypatch):
    invalid_dataset = {
        **DATASET,
        "table_name": "customers"
    }

    setup_fake_dataset(
        monkeypatch,
        dataset=invalid_dataset,
        columns=DATASET_COLUMNS,
        profile=DATASET_PROFILE
    )

    with pytest.raises(
        ValueError,
        match="Invalid dataset table name"
    ):
        schema_retriever.get_dataset_schema(
            DATASET_ID,
            USER_ID
        )


# --------------------------------------------------
# 6. Dataset profiling
# --------------------------------------------------

def test_dataset_profiling_failure(monkeypatch):
    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=DATASET_COLUMNS,
        profile=DATASET_PROFILE
    )

    def fake_analyze_dataset(dataset_id, user_id):
        raise RuntimeError("Simulated profiling failure")

    monkeypatch.setattr(
        schema_retriever,
        "analyze_dataset",
        fake_analyze_dataset
    )

    with pytest.raises(
        RuntimeError,
        match="Unable to retrieve dataset profiling information"
    ):
        schema_retriever.get_dataset_schema(
            DATASET_ID,
            USER_ID
        )


def test_profile_overview_is_included(monkeypatch):
    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=DATASET_COLUMNS,
        profile=DATASET_PROFILE
    )

    schema = schema_retriever.get_dataset_schema(
        DATASET_ID,
        USER_ID
    )

    assert schema["profile_overview"] == {
        "actual_rows": 51,
        "total_columns": 3
    }


def test_profile_column_information_is_included(monkeypatch):
    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=DATASET_COLUMNS,
        profile=DATASET_PROFILE
    )

    schema = schema_retriever.get_dataset_schema(
        DATASET_ID,
        USER_ID
    )

    customer_column = schema["columns"][0]

    assert customer_column["column_name"] == "Customer_ID"
    assert customer_column["inferred_data_type"] == "numeric"
    assert customer_column["missing_percentage"] == 0

    assert customer_column["numerical_statistics"] == {
        "min": 1,
        "max": 51,
        "mean": 26.0
    }


def test_profile_missing_and_unique_counts_are_included(monkeypatch):
    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=DATASET_COLUMNS,
        profile=DATASET_PROFILE
    )

    schema = schema_retriever.get_dataset_schema(
        DATASET_ID,
        USER_ID
    )

    spend_column = schema["columns"][2]

    assert spend_column["profile_missing_values"] == 1
    assert spend_column["profile_unique_values"] == 3
    assert spend_column["non_null_values"] == 50


def test_missing_profile_information_is_handled(monkeypatch):
    incomplete_profile = {
        "overview": {},
        "status": "success",
        "columns": []
    }

    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=DATASET_COLUMNS,
        profile=incomplete_profile
    )

    schema = schema_retriever.get_dataset_schema(
        DATASET_ID,
        USER_ID
    )

    assert schema["profile_status"] == "success"
    assert schema["profile_overview"] == {}
    assert len(schema["columns"]) == 3

    assert "inferred_data_type" not in schema["columns"][0]
    assert "numerical_statistics" not in schema["columns"][0]


def test_profile_defaults_to_unknown_status(monkeypatch):
    profile_without_status = {
        "overview": {},
        "columns": []
    }

    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=DATASET_COLUMNS,
        profile=profile_without_status
    )

    schema = schema_retriever.get_dataset_schema(
        DATASET_ID,
        USER_ID
    )

    assert schema["profile_status"] == "unknown"


# --------------------------------------------------
# 7. Privacy protection
# --------------------------------------------------

def test_raw_sample_values_are_not_exposed(monkeypatch):
    profile_with_samples = {
        "overview": {},
        "status": "success",
        "columns": [
            {
                "column_name": "Country",
                "inferred_data_type": "categorical",
                "sample_values": [
                    "Germany",
                    "India"
                ],
                "top_categories": [
                    {
                        "value": "Germany",
                        "count": 20
                    }
                ]
            }
        ]
    }

    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=DATASET_COLUMNS,
        profile=profile_with_samples
    )

    schema = schema_retriever.get_dataset_schema(
        DATASET_ID,
        USER_ID
    )

    country_column = schema["columns"][1]

    assert "sample_values" not in country_column
    assert "top_categories" not in country_column

    formatted_schema = schema_retriever.format_schema_for_prompt(
        schema
    )

    assert "Germany" not in formatted_schema


# --------------------------------------------------
# 8. Format schema for AI prompts
# --------------------------------------------------

def test_format_schema_for_prompt_basic_information(monkeypatch):
    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=DATASET_COLUMNS,
        profile=DATASET_PROFILE
    )

    schema = schema_retriever.get_dataset_schema(
        DATASET_ID,
        USER_ID
    )

    formatted = schema_retriever.format_schema_for_prompt(
        schema
    )

    assert "Dataset Name: Customer Dataset" in formatted
    assert f"Database Table: {TABLE_NAME}" in formatted
    assert "Total Rows: 51" in formatted
    assert "Total Columns: 3" in formatted

    assert "Customer_ID" in formatted
    assert "Country" in formatted
    assert "Monthly_Spend_EUR" in formatted


def test_format_schema_includes_numerical_statistics(monkeypatch):
    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=DATASET_COLUMNS,
        profile=DATASET_PROFILE
    )

    schema = schema_retriever.get_dataset_schema(
        DATASET_ID,
        USER_ID
    )

    formatted = schema_retriever.format_schema_for_prompt(
        schema
    )

    assert "Numerical Statistics" in formatted
    assert "min: 9.99" in formatted
    assert "max: 49.99" in formatted
    assert "mean: 28.5" in formatted


def test_format_schema_includes_boolean_distribution():
    schema = {
        "dataset_name": "Test Dataset",
        "table_name": TABLE_NAME,
        "total_rows": 10,
        "total_columns": 1,
        "profile_overview": {},
        "columns": [
            {
                "column_name": "Is_Active",
                "data_type": "varchar",
                "inferred_data_type": "boolean",
                "missing_values": 0,
                "unique_values": 2,
                "boolean_distribution": {
                    "yes": 7,
                    "no": 3
                }
            }
        ]
    }

    formatted = schema_retriever.format_schema_for_prompt(
        schema
    )

    assert "Boolean Distribution" in formatted
    assert "yes" in formatted
    assert "no" in formatted


def test_format_schema_includes_date_information():
    schema = {
        "dataset_name": "Test Dataset",
        "table_name": TABLE_NAME,
        "total_rows": 10,
        "total_columns": 1,
        "profile_overview": {},
        "columns": [
            {
                "column_name": "Registration_Date",
                "data_type": "varchar",
                "inferred_data_type": "date",
                "missing_values": 0,
                "unique_values": 5,
                "date_information": {
                    "detected": True,
                    "sample_formats": ["%Y-%m-%d"]
                }
            }
        ]
    }

    formatted = schema_retriever.format_schema_for_prompt(
        schema
    )

    assert "Date Information" in formatted
    assert "Registration_Date" in formatted
    assert "sample_formats" in formatted


def test_format_schema_handles_missing_optional_fields():
    schema = {
        "dataset_name": "Test Dataset",
        "table_name": TABLE_NAME,
        "total_rows": 10,
        "total_columns": 1,
        "profile_overview": {},
        "columns": [
            {
                "column_name": "Country",
                "data_type": "varchar",
                "missing_values": 0,
                "unique_values": 3
            }
        ]
    }

    formatted = schema_retriever.format_schema_for_prompt(
        schema
    )

    assert "Country" in formatted
    assert "Original Data Type: varchar" in formatted
    assert "Missing Values: 0" in formatted
    assert "Unique Values: 3" in formatted


# --------------------------------------------------
# 9. JSON serialization compatibility
# --------------------------------------------------

def test_schema_profile_values_are_json_safe(monkeypatch):
    profile = {
        "overview": {
            "average": Decimal("25.50")
        },
        "status": "success",
        "columns": [
            {
                "column_name": "Monthly_Spend_EUR",
                "inferred_data_type": "numeric",
                "numerical_statistics": {
                    "mean": Decimal("25.50")
                }
            }
        ]
    }

    setup_fake_dataset(
        monkeypatch,
        dataset=DATASET,
        columns=DATASET_COLUMNS,
        profile=profile
    )

    schema = schema_retriever.get_dataset_schema(
        DATASET_ID,
        USER_ID
    )

    assert schema["profile_overview"]["average"] == 25.50

    assert (
        schema["columns"][2]["numerical_statistics"]["mean"]
        == 25.50
    )

    # This confirms the schema can be serialized as JSON.
    import json

    serialized_schema = json.dumps(schema)

    assert isinstance(serialized_schema, str)
    assert "Customer Dataset" in serialized_schema
