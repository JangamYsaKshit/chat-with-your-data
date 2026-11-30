
import pandas as pd

from backend.dataset_storage import store_dataframe


# ==========================================
# 1. Create a sample dataset
# ==========================================

data = {
    "Product": ["Laptop", "Mouse", "Keyboard", "Monitor"],
    "Price": [899.99, 25.50, 45.00, 199.99],
    "Quantity": [5, 20, 15, 8]
}

df = pd.DataFrame(data)


# ==========================================
# 2. Store dataset in MySQL
# ==========================================

try:
    result = store_dataframe(
        df=df,
        user_id=1,
        original_filename="sample_sales.csv",
        file_size_bytes=500
    )

    print("\n================================")
    print("DATASET STORED SUCCESSFULLY!")
    print("================================")

    print("Dataset ID:", result["dataset_id"])
    print("Table Name:", result["table_name"])
    print("Dataset Name:", result["dataset_name"])
    print("Total Rows:", result["total_rows"])
    print("Total Columns:", result["total_columns"])
    print("Status:", result["status"])

except Exception as error:

    print("\n================================")
    print("DATASET STORAGE FAILED!")
    print("================================")

    print("Error:", error)
