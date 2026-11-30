
from backend.dataset_deletion import delete_dataset
from backend.dataset_retrieval import get_dataset_by_id


# ==========================================
# Test 1: Invalid dataset ID
# ==========================================

print("\n========== INVALID DATASET ID TEST ==========")

try:

    delete_dataset(
        dataset_id=-1,
        user_id=1
    )

except Exception as error:
    print("Invalid dataset ID correctly rejected:", error)


# ==========================================
# Test 2: Ownership protection
# ==========================================

print("\n========== OWNERSHIP TEST ==========")

try:

    delete_dataset(
        dataset_id=1,
        user_id=999
    )

except Exception as error:
    print("Unauthorized deletion correctly rejected:", error)


# ==========================================
# Test 3: Delete dataset
# ==========================================

print("\n========== DATASET DELETION TEST ==========")

try:

    result = delete_dataset(
        dataset_id=1,
        user_id=1
    )

    print("Dataset ID:", result["dataset_id"])
    print("Dataset Name:", result["dataset_name"])
    print("Status:", result["status"])
    print("Message:", result["message"])


# ==========================================
# Test 4: Verify deletion
# ==========================================

    deleted_dataset = get_dataset_by_id(
        dataset_id=1,
        user_id=1
    )

    print("\n========== DELETION VERIFICATION ==========")

    print("Dataset after deletion:", deleted_dataset)

except Exception as error:
    print("Dataset deletion failed:", error)
