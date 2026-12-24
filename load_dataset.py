import pandas as pd

# Load the CSV file
df = pd.read_csv('dataset.csv')

# Print column names
print("Column names:")
print(df.columns.tolist())
print()

# Print first 5 rows
print("First 5 rows:")
print(df.head())
