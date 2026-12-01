"""Punto de extensión para la carga a base de datos (fase pendiente).

La limpieza ya deja el DataFrame con las columnas de ``config.OUTPUT_COLUMNS``
listas para insertarse en la tabla ``dbo.InfraccionesTransito`` de SQL Server.

La implementación de la carga se hará en una fase posterior. Por ahora este
módulo solo documenta el contrato esperado.
"""

import pandas as pd

TABLE_NAME = "dbo.InfraccionesTransito"

EXPECTED_SCHEMA = """
CREATE TABLE dbo.InfraccionesTransito (
    ID         INT IDENTITY(1,1) PRIMARY KEY,
    INFRACCION NVARCHAR(500) NOT NULL,
    ANIO       SMALLINT      NOT NULL,
    MES        NVARCHAR(15)  NOT NULL,
    MES_NUM    TINYINT       NOT NULL,
    CANTIDAD   BIGINT        NULL,
    FECHA      DATE          NOT NULL,
    CONSTRAINT UQ_Infracciones_Mes UNIQUE (INFRACCION, ANIO, MES_NUM)
)
"""


def load_infracciones(df: pd.DataFrame) -> None:
    """Carga el DataFrame procesado en SQL Server (no implementado aún)."""
    raise NotImplementedError(
        "La carga a la base de datos todavía no está implementada. "
        "El CSV procesado en data/processed/ ya está listo para cargarse."
    )
