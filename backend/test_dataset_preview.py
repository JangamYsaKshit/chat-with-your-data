
from backend.dataset_preview import preview_dataset


# ==========================================
# Test 1: Preview first 10 rows
# ==========================================

print("\n========== DATASET PREVIEW ==========")

try:

    result = preview_dataset(
        dataset_id=1,
        user_id=1,
        limit=10
    )

    print("Dataset Name:", result["dataset_name"])
    print("Dataset ID:", result["dataset_id"])
    print("Table Name:", result["table_name"])
    print("Columns:", result["columns"])
    print("Rows Returned:", result["total_rows_returned"])

    print("\nDataset Records:")

    for row in result["data"]:
        print(row)

except Exception as error:
    print("Preview failed:", error)


# ==========================================
# Test 2: Preview with custom row limit
# ==========================================

print("\n========== CUSTOM PREVIEW LIMIT ==========")

try:

    result = preview_dataset(
        dataset_id=1,
        user_id=1,
        limit=25
    )

    print("Requested Limit: 25")
    print("Rows Returned:", result["total_rows_returned"])

except Exception as error:
    print("Preview failed:", error)


# ==========================================
# Test 3: Ownership protection
# ==========================================

print("\n========== OWNERSHIP TEST ==========")

try:

    result = preview_dataset(
        dataset_id=1,
        user_id=999,
        limit=10
    )

    print(result)

except Exception as error:
    print("Access correctly denied:", error)


# ==========================================
# Test 4: Invalid preview limit
# ==========================================

print("\n========== INVALID LIMIT TEST ==========")

try:

    result = preview_dataset(
        dataset_id=1,
        user_id=1,
        limit=500
    )

    print(result)

except Exception as error:
    print("Invalid limit correctly rejected:", error)
