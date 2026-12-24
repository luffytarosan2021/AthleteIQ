import pandas as pd

def map_row_to_system_input(df, row_index=0, column_mapping=None):
    """
    Map dataset columns to required system inputs.

    Args:
        df: pandas DataFrame
        row_index: row number to extract (default: 0)
        column_mapping: dict mapping required fields to actual column names
                       e.g., {'sleep_hours': 'sleep', 'heart_rate': 'hr'}

    Returns:
        Dictionary with standardized keys for one row
    """
    required_fields = ['sleep_hours', 'heart_rate', 'stress_level', 'hydration_level']

    # Default mapping - assumes columns exist with these names or similar
    if column_mapping is None:
        column_mapping = {
            'sleep_hours': 'sleep_hours',
            'heart_rate': 'heart_rate',
            'stress_level': 'stress_level',
            'hydration_level': 'hydration_level'
        }

    # Extract row
    row = df.iloc[row_index]

    # Map to required format
    result = {}
    for field, col_name in column_mapping.items():
        if col_name in df.columns:
            result[field] = row[col_name]
        else:
            result[field] = None

    return result


# Example usage
if __name__ == "__main__":
    # Load dataset
    df = pd.read_csv('dataset.csv')

    # Map first row (auto-map with default column names)
    system_input = map_row_to_system_input(df)
    print("System Input (Row 0):")
    print(system_input)

    # Example with custom column mapping
    # custom_mapping = {
    #     'sleep_hours': 'sleep',
    #     'heart_rate': 'hr',
    #     'stress_level': 'stress',
    #     'hydration_level': 'water_intake'
    # }
    # system_input = map_row_to_system_input(df, row_index=0, column_mapping=custom_mapping)
    # print(system_input)
