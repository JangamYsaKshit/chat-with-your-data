
from pprint import pprint

from backend.dataset_analysis import analyze_dataset
from backend.dataset_retrieval import get_user_datasets


USER_ID = 1


# Get the user's uploaded datasets
datasets = get_user_datasets(USER_ID)

if not datasets:
    raise RuntimeError(
        "No datasets found. Upload a dataset before testing."
    )

# Select the latest uploaded dataset
dataset = datasets[0]


print("\n===== DATASET ANALYSIS TEST =====")

result = analyze_dataset(
    dataset_id=dataset["dataset_id"],
    user_id=USER_ID
)


print("\nDataset Name:")
print(result["dataset_name"])


print("\nDataset Overview:")
pprint(result["overview"])


print("\nColumn Analysis:")

for column in result["columns"]:

    print("\n------------------------------")

    print("Column:", column["column_name"])
    print("Data Type:", column["data_type"])
    print("Missing Values:", column["missing_values"])
    print("Unique Values:", column["unique_values"])

    if "numerical_statistics" in column:
        print("\nNumerical Statistics:")
        pprint(column["numerical_statistics"])

    if "top_values" in column:
        print("\nTop Values:")
        pprint(column["top_values"])


# Test dataset ownership protection
print("\n===== OWNERSHIP TEST =====")

try:
    analyze_dataset(
        dataset_id=dataset["dataset_id"],
        user_id=999
    )

except ValueError as error:
    print("Unauthorized access correctly rejected.")
    print("Message:", error)


# Test invalid dataset ID
print("\n===== INVALID ID TEST =====")

try:
    analyze_dataset(
        dataset_id=-1,
        user_id=USER_ID
    )

except ValueError as error:
    print("Invalid dataset ID correctly rejected.")
    print("Message:", error)


print("\nAll analysis tests completed.")
