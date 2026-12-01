import pandas as pd
from pathlib import Path

raw = Path("data/raw")

old_file = raw / "Infracciones-de-Transito-DIGESETT-2018-2026.csv"
new_file = raw / "Infracciones-de-Transito-DIGESETT-2018-2026-1.csv"

old = pd.read_csv(old_file, sep=";", encoding="cp1252")
new = pd.read_csv(new_file, sep=";", encoding="cp1252")

print("ARCHIVO ANTERIOR:", old.shape)
print("ARCHIVO NUEVO:", new.shape)

print("\nCOLUMNAS:")
print(old.columns.tolist() == new.columns.tolist())

print("\nÚLTIMOS REGISTROS:")
print(new.tail(10).to_string(index=False))

old = pd.read_csv(old_file, sep=";", encoding="cp1252")
new = pd.read_csv(new_file, sep=";", encoding="cp1252")

months = [
    "ENERO", "FEBRERO", "MARZO", "ABRIL",
    "MAYO", "JUNIO", "JULIO", "AGOSTO",
    "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"
]

# Comparar todos los valores
comparison = old.compare(new)

print("Celdas modificadas:", len(comparison))

# Totales mensuales de 2026
data_2026 = new[new["AÑO"] == 2026]

print("\nTOTALES MENSUALES 2026:")
print(data_2026[months].sum().to_string())

print("\nMESES CON DATOS:")
for month in months:
    total = data_2026[month].sum()
    print(f"{month}: {total:,}")

changes = old.compare(new)

print(changes.to_string())


# Comparar totales de ambas versiones para 2026

for label, df in [
    ("ANTERIOR", old),
    ("NUEVO", new)
]:
    totals = df[df["AÑO"] == 2026][months].sum()

    print(f"\n{label}")
    print(totals)