# Scripts legacy

Estos scripts son la versión original del proyecto y se conservan solo como
referencia histórica. Su lógica ya fue migrada y reorganizada en
`src/trafico_rd/`.

| Script | Qué hacía |
|---|---|
| `data.py` | Primera versión de exploración, limpieza y exportación. |
| `datacompare.py` | Comparación exploratoria entre los dos CSV crudos. |
| `dataprepare.py` | Pipeline anterior con auditoría y carga a SQL Server. |

No forman parte del pipeline actual y no deben ejecutarse desde esta carpeta:
sus rutas asumían que vivían en la raíz del proyecto.

El pipeline vigente se ejecuta con `python main.py` desde la raíz.
