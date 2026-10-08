import kagglehub
import os
import pandas as pd

# Download latest version
path = kagglehub.dataset_download("ziya07/smart-meter-electricity-consumption-dataset")
print("Path to dataset files:", path)

for f in os.listdir(path):
    print("Found file:", f)

csv_files = [f for f in os.listdir(path) if f.endswith('.csv')]
if csv_files:
    df = pd.read_csv(os.path.join(path, csv_files[0]))
    print("Columns:", df.columns)
    print(df.head())
    print("Data types:")
    print(df.dtypes)
