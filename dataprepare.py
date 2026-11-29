
import pandas as pd
import pyodbc

from pathlib import Path


# ============================================================
# 1. CONFIGURACIÓN
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

OLD_FILE = RAW_DIR / "Infracciones-de-Transito-DIGESETT-2018-2026.csv"
NEW_FILE = RAW_DIR / "Infracciones-de-Transito-DIGESETT-2018-2026-1.csv"

OUTPUT_CSV = PROCESSED_DIR / "infracciones_transito_limpio.csv"
AUDIT_CSV = PROCESSED_DIR / "auditoria_actualizacion.csv"

DATABASE = "TraficoRD"
SERVER = r"localhost\SQLEXPRESS"
DRIVER = "ODBC Driver 18 for SQL Server"

MONTHS = [
    "ENERO", "FEBRERO", "MARZO", "ABRIL",
    "MAYO", "JUNIO", "JULIO", "AGOSTO",
    "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"
]

MONTH_MAP = {
    month: number
    for number, month in enumerate(MONTHS, start=1)
}

EXPECTED_COLUMNS = ["INFRACCIONES", *MONTHS, "AÑO"]


# ============================================================
# 2. CARGA Y NORMALIZACIÓN DE ARCHIVOS
# ============================================================

def load_csv(file_path):

    if not file_path.exists():
        raise FileNotFoundError(f"No existe el archivo: {file_path}")

    df = pd.read_csv(
        file_path,
        sep=";",
        encoding="cp1252"
    )

    df.columns = df.columns.str.strip().str.upper()

    if set(df.columns) != set(EXPECTED_COLUMNS):
        raise ValueError(
            f"Las columnas de {file_path.name} no coinciden "
            "con la estructura esperada."
        )

    df = df[EXPECTED_COLUMNS].copy()

    # Normalizar nombres de infracciones
    df["INFRACCIONES"] = (
        df["INFRACCIONES"]
        .astype("string")
        .str.strip()
    )

    if df["INFRACCIONES"].isna().any() or df["INFRACCIONES"].eq("").any():
        raise ValueError("Existen infracciones sin nombre.")

    # Convertir año
    df["AÑO"] = pd.to_numeric(df["AÑO"], errors="coerce")

    if df["AÑO"].isna().any():
        raise ValueError("Existen registros con años inválidos.")

    if not df["AÑO"].mod(1).eq(0).all():
        raise ValueError("El campo AÑO contiene valores no enteros.")

    df["AÑO"] = df["AÑO"].astype("int64")

    # Convertir cantidades mensuales
    for month in MONTHS:

        original = df[month]
        converted = pd.to_numeric(original, errors="coerce")

        invalid = original.notna() & converted.isna()

        if invalid.any():
            examples = original[invalid].head(5).tolist()
            raise ValueError(
                f"Valores no numéricos en {month}: {examples}"
            )

        if (converted.dropna() < 0).any():
            raise ValueError(f"Hay cantidades negativas en {month}.")

        if not converted.dropna().mod(1).eq(0).all():
            raise ValueError(f"Hay cantidades no enteras en {month}.")

        df[month] = converted.astype("Int64")

    # Evitar claves duplicadas
    if df.duplicated(["INFRACCIONES", "AÑO"]).any():
        raise ValueError(
            "Hay combinaciones duplicadas de INFRACCIONES y AÑO."
        )

    return df


# ============================================================
# 3. COMPARACIÓN Y AUDITORÍA
# ============================================================

def compare_versions(old, new):

    print("\nCOMPARANDO VERSIONES...")

    merged = old.merge(
        new,
        on=["INFRACCIONES", "AÑO"],
        how="outer",
        suffixes=("_ANTERIOR", "_NUEVO"),
        indicator=True,
        validate="one_to_one"
    )

    changes = []

    for _, row in merged.iterrows():

        status = row["_merge"]

        if status == "left_only":

            changes.append({
                "INFRACCIONES": row["INFRACCIONES"],
                "AÑO": row["AÑO"],
                "TIPO_CAMBIO": "REGISTRO_ELIMINADO",
                "COLUMNA": None,
                "VALOR_ANTERIOR": None,
                "VALOR_NUEVO": None
            })

        elif status == "right_only":

            changes.append({
                "INFRACCIONES": row["INFRACCIONES"],
                "AÑO": row["AÑO"],
                "TIPO_CAMBIO": "REGISTRO_NUEVO",
                "COLUMNA": None,
                "VALOR_ANTERIOR": None,
                "VALOR_NUEVO": None
            })

        else:

            for month in MONTHS:

                previous = row[f"{month}_ANTERIOR"]
                current = row[f"{month}_NUEVO"]

                # NaN y NaN representan el mismo valor
                if pd.isna(previous) and pd.isna(current):
                    continue

                if previous != current:

                    changes.append({
                        "INFRACCIONES": row["INFRACCIONES"],
                        "AÑO": row["AÑO"],
                        "TIPO_CAMBIO": "VALOR_MODIFICADO",
                        "COLUMNA": month,
                        "VALOR_ANTERIOR": previous,
                        "VALOR_NUEVO": current
                    })

    audit = pd.DataFrame(
        changes,
        columns=[
            "INFRACCIONES",
            "AÑO",
            "TIPO_CAMBIO",
            "COLUMNA",
            "VALOR_ANTERIOR",
            "VALOR_NUEVO"
        ]
    )

    audit.to_csv(
        AUDIT_CSV,
        index=False,
        encoding="utf-8-sig"
    )

    print("Registros anteriores:", len(old))
    print("Registros nuevos:", len(new))
    print("Cambios detectados:", len(audit))

    if not audit.empty:
        print("\nRESUMEN DE CAMBIOS:")
        print(
            audit.groupby(["TIPO_CAMBIO", "COLUMNA"], dropna=False)
            .size()
            .to_string()
        )

    return audit


# ============================================================
# 4. TRANSFORMACIÓN DE DATOS
# ============================================================

def transform_data(df):

    print("\nTRANSFORMANDO DATOS...")

    processed = df.melt(
        id_vars=["INFRACCIONES", "AÑO"],
        value_vars=MONTHS,
        var_name="MES",
        value_name="CANTIDAD"
    )

    # Estandarizar nombres
    processed = processed.rename(columns={
        "INFRACCIONES": "INFRACCION",
        "AÑO": "ANIO"
    })

    # Crear número de mes
    processed["MES_NUM"] = processed["MES"].map(MONTH_MAP)

    # Crear fecha usando el primer día de cada mes
    processed["FECHA"] = pd.to_datetime({
        "year": processed["ANIO"],
        "month": processed["MES_NUM"],
        "day": 1
    })

    processed["CANTIDAD"] = processed["CANTIDAD"].astype("Int64")

    processed = processed[
        [
            "INFRACCION",
            "ANIO",
            "MES",
            "MES_NUM",
            "CANTIDAD",
            "FECHA"
        ]
    ]

    # Validar granularidad
    if processed.duplicated(
        ["INFRACCION", "ANIO", "MES_NUM"]
    ).any():
        raise ValueError("Hay registros mensuales duplicados.")

    return processed


# ============================================================
# 5. EXPORTAR CSV PROCESADO
# ============================================================

def export_data(df):

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    df.to_csv(
        OUTPUT_CSV,
        index=False,
        encoding="utf-8-sig",
        date_format="%Y-%m-%d"
    )

    print("\nCSV PROCESADO:")
    print(OUTPUT_CSV)

    print("\nDIMENSIONES:")
    print(df.shape)

    print("\nVALORES NULOS:")
    print(df.isna().sum().to_string())


# ============================================================
# 6. CREAR BASE DE DATOS SQL SERVER
# ============================================================

def create_database():

    connection_string = (
        f"DRIVER={{{DRIVER}}};"
        f"SERVER={SERVER};"
        "DATABASE=master;"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )

    connection = pyodbc.connect(
        connection_string,
        autocommit=True
    )

    cursor = connection.cursor()

    cursor.execute(
        f"""
        IF DB_ID(N'{DATABASE}') IS NULL
        BEGIN
            CREATE DATABASE [{DATABASE}]
        END
        """
    )

    cursor.close()
    connection.close()

    print(f"\nBase de datos [{DATABASE}] verificada.")


# ============================================================
# 7. CREAR TABLA E IMPORTAR DATOS
# ============================================================

def load_database(df):

    connection_string = (
        f"DRIVER={{{DRIVER}}};"
        f"SERVER={SERVER};"
        f"DATABASE={DATABASE};"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )

    connection = pyodbc.connect(connection_string)
    cursor = connection.cursor()

    try:

        cursor.execute("""
            IF OBJECT_ID(
                'dbo.InfraccionesTransito',
                'U'
            ) IS NULL
            BEGIN
                CREATE TABLE dbo.InfraccionesTransito (

                    ID INT IDENTITY(1,1) PRIMARY KEY,

                    INFRACCION NVARCHAR(500) NOT NULL,

                    ANIO SMALLINT NOT NULL,

                    MES NVARCHAR(15) NOT NULL,

                    MES_NUM TINYINT NOT NULL,

                    CANTIDAD BIGINT NULL,

                    FECHA DATE NOT NULL,

                    CONSTRAINT UQ_Infracciones_Mes
                    UNIQUE (INFRACCION, ANIO, MES_NUM)
                )
            END
        """)

        # Preparar registros para SQL Server
        records = []

        for row in df.itertuples(index=False):

            cantidad = (
                None
                if pd.isna(row.CANTIDAD)
                else int(row.CANTIDAD)
            )

            records.append((
                str(row.INFRACCION),
                int(row.ANIO),
                str(row.MES),
                int(row.MES_NUM),
                cantidad,
                row.FECHA.date()
            ))

        # Actualización completa de la tabla
        cursor.execute("TRUNCATE TABLE dbo.InfraccionesTransito")

        cursor.fast_executemany = True

        cursor.executemany("""
            INSERT INTO dbo.InfraccionesTransito (
                INFRACCION,
                ANIO,
                MES,
                MES_NUM,
                CANTIDAD,
                FECHA
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, records)

        connection.commit()

        print("\nIMPORTACIÓN COMPLETADA.")
        print("Registros insertados:", len(records))

    except Exception:

        connection.rollback()
        raise

    finally:

        cursor.close()
        connection.close()


# ============================================================
# 8. EJECUCIÓN PRINCIPAL
# ============================================================

def main():

    print("=" * 55)
    print("PROYECTO TRAFICO RD - ACTUALIZACIÓN DE DATOS")
    print("=" * 55)

    # Cargar archivos
    old = load_csv(OLD_FILE)
    new = load_csv(NEW_FILE)

    print("\nARCHIVO ANTERIOR:", old.shape)
    print("ARCHIVO NUEVO:", new.shape)

    # Auditoría
    audit = compare_versions(old, new)

    # Trabajar con la versión más reciente
    processed = transform_data(new)

    # Exportar CSV
    export_data(processed)

    # Crear base de datos
    create_database()

    # Importar información
    load_database(processed)

    print("\n" + "=" * 55)
    print("PROCESO FINALIZADO CORRECTAMENTE")
    print("=" * 55)


if __name__ == "__main__":
    main()
