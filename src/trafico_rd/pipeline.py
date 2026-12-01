"""Orquestación del pipeline de datos de tránsito.

Flujo:
    1. Cargar y normalizar el snapshot actual.
    2. Auditar contra el estado anterior y validar integridad (opcional).
    3. Transformar a formato largo y recortar meses incompletos.
    4. Exportar el CSV y guardar el snapshot actual como nuevo estado.
    5. Cargar a base de datos (pendiente, fuera de alcance por ahora).
"""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from . import audit as audit_module
from . import cleaning, config, io


@dataclass(frozen=True)
class PipelineResult:
    """Resultado de una ejecución del pipeline."""

    processed: pd.DataFrame
    audit: pd.DataFrame | None
    output_path: Path
    audit_path: Path | None
    baseline_path: Path


def run_pipeline(
    raw_file: str | Path = config.DEFAULT_RAW_FILE,
    output_file: str | Path = config.DEFAULT_OUTPUT_FILE,
    audit_file: str | Path = config.DEFAULT_AUDIT_FILE,
    baseline_file: str | Path = config.DEFAULT_BASELINE_FILE,
    compare: bool = True,
) -> PipelineResult:
    """Ejecuta todas las fases de limpieza y deja los datos listos."""
    raw_file = Path(raw_file)
    output_file = Path(output_file)
    audit_file = Path(audit_file)
    baseline_file = Path(baseline_file)

    print("=" * 60)
    print("PIPELINE TRAFICO RD")
    print("=" * 60)

    # --------------------------------------------------------
    # FASE 1: cargar y normalizar el snapshot actual
    # --------------------------------------------------------
    print(f"\n[1/4] Cargando datos: {raw_file.name}")

    raw = io.load_raw_csv(raw_file)
    current = cleaning.normalize_raw(raw, source=raw_file.name)

    print(f"      Registros crudos: {len(current)}")
    print(f"      Infracciones: {current['INFRACCIONES'].nunique()}")
    print(f"      Años: {int(current['AÑO'].min())} - {int(current['AÑO'].max())}")

    # --------------------------------------------------------
    # FASE 2: auditar contra el estado anterior
    # --------------------------------------------------------
    audit_df: pd.DataFrame | None = None
    audit_path: Path | None = None

    if compare:
        same_file = raw_file.resolve() == baseline_file.resolve()

        if baseline_file.exists() and not same_file:
            print(
                "\n[2/4] Auditando contra el estado anterior: "
                f"{baseline_file.name}"
            )

            baseline_raw = io.load_raw_csv(baseline_file)
            previous = cleaning.normalize_raw(
                baseline_raw,
                source=baseline_file.name,
            )

            # Se guarda la auditoría antes de validar para poder revisarla
            # si la actualización se rechaza por integridad.
            audit_df = audit_module.compare_versions(previous, current)
            io.save_csv(audit_df, audit_file)
            audit_path = audit_file

            print(f"      Cambios detectados: {len(audit_df)}")

            summary = audit_module.summarize(audit_df)

            if not summary.empty:
                print(summary.to_string(index=False))

            audit_module.validate_integrity(previous, current)

            print("      Integridad: OK")
            print(f"      Auditoría: {audit_file}")
        else:
            print(
                "\n[2/4] No hay estado anterior; se omite la auditoría."
            )
    else:
        print("\n[2/4] Auditoría omitida (--skip-audit)")

    # --------------------------------------------------------
    # FASE 3: transformar y limpiar
    # --------------------------------------------------------
    print("\n[3/4] Transformando a formato largo...")

    processed = cleaning.to_long_format(current)
    processed = cleaning.trim_incomplete_year(processed)
    processed = cleaning.sort_data(processed)
    processed = cleaning.validate_processed(processed)

    print(f"      Registros procesados: {len(processed)}")
    print(f"      Columnas: {list(processed.columns)}")

    # --------------------------------------------------------
    # FASE 4: exportar y actualizar el estado anterior
    # --------------------------------------------------------
    io.save_csv(
        processed,
        output_file,
        date_format=config.OUTPUT_DATE_FORMAT,
    )

    print(f"\n[4/4] CSV procesado: {output_file}")

    if raw_file.resolve() != baseline_file.resolve():
        io.copy_file(raw_file, baseline_file)

    print(f"      Estado anterior: {baseline_file}")

    # --------------------------------------------------------
    # FASE 5: carga a base de datos (pendiente)
    # --------------------------------------------------------
    # Cuando se implemente la carga, esta sería la última fase:
    #
    #     from . import database
    #     database.load_infracciones(processed)
    #
    # Por ahora el pipeline termina dejando el CSV listo para analizar.

    print("\n" + "=" * 60)
    print("PIPELINE FINALIZADO CORRECTAMENTE")
    print("=" * 60)

    return PipelineResult(
        processed=processed,
        audit=audit_df,
        output_path=output_file,
        audit_path=audit_path,
        baseline_path=baseline_file,
    )
