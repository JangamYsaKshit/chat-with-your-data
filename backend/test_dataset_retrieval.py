
from backend.dataset_retrieval import (
    get_user_datasets,
    get_dataset_by_id,
    get_dataset_columns
)


# ==========================================
# Test 1: Retrieve all datasets
# ==========================================

print("\n========== USER DATASETS ==========")

datasets = get_user_datasets(user_id=1)

for dataset in datasets:
    print(dataset)


# ==========================================
# Test 2: Retrieve one dataset
# ==========================================

print("\n========== SINGLE DATASET ==========")

dataset = get_dataset_by_id(
    dataset_id=1,
    user_id=1
)

print(dataset)


# ==========================================
# Test 3: Retrieve dataset columns
# ==========================================

print("\n========== DATASET COLUMNS ==========")

columns = get_dataset_columns(
    dataset_id=1,
    user_id=1
)

for column in columns:
    print(column)


# ==========================================
# Test 4: Check ownership protection
# ==========================================

print("\n========== OWNERSHIP TEST ==========")

unauthorized_dataset = get_dataset_by_id(
    dataset_id=1,
    user_id=999
)

print("Unauthorized dataset:", unauthorized_dataset)
