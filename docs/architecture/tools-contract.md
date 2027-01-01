# Contrato de Tools — v0.1

> **Este documento es el source of truth del API MCP.** Cualquier cambio requiere ADR + bump de versión.
> Si implementas una tool, su schema y comportamiento **deben** coincidir 1:1 con lo aquí descrito.

## Principio de diseño

**Una tool, una operación.** No existen tools "multitool" que acepten SQL arbitrario de cualquier tipo. Cada tool valida internamente que el SQL recibido sea del tipo esperado.

## Campos de diagnóstico (timing y UX)

- **`duration_ms`**: entero ≥ 0; tiempo de pared en milisegundos para la mayoría de tools de lectura que abren sesión a Netezza (`nz_list_*`, `nz_describe_*`, `nz_get_*_ddl`, `nz_get_procedure_*`, etc.; también `nz_query_select` / `nz_table_sample`).
- **`nz_table_stats`**: `skew_class` (`balanced` \| `moderate` \| `severe`) según umbrales documentados en código; `stats_last_analyzed` desde `_v_statistic` cuando exista fila/columna.
- **`nz_get_procedure_ddl`**: `size_bytes` (UTF-8) del texto devuelto, `truncated` + `hint` cuando el DDL supera `max_bytes` (default ~100 KB), `warning` cuando el texto devuelto supera ~100 KB (solo posible si se sube `max_bytes`). Ver ADR 0018.
- **`nz_list_procedures`**: `max_rows` opcional (default = `max_rows_default` del perfil, cap `MAX_ROWS_CAP` = 1000); `truncated` + `hint` cuando el esquema tiene más procedimientos que `max_rows`. Ver ADR 0018.
- **`nz_list_tables` / `nz_list_views` / `nz_list_schemas` / `nz_list_databases`**: mismo patrón que `nz_list_procedures` — `max_rows` opcional (default = `max_rows_default` del perfil, cap `MAX_ROWS_CAP`); `truncated` + `hint` cuando hay más objetos que `max_rows` (issue #305).
- **`nz_get_table_ddl`**: `notes` lista de cadenas i18n; `reconstructed` indica reconstrucción desde catálogo.
- **`nz_export_ddl`**: respuesta MCP con `content` (bloques `EmbeddedResource` `text/sql` + `TextContent` resumen) y `meta` (incluye `resource_uri` `nz-mcp://ddl/...`, `duration_ms`, y campos opcionales alineados con table/view/procedure). Cuando se pasa `output_path`, `meta` añade `output_path`, `bytes_written`, `sha256` del archivo escrito, `preview`, `resource_in_response` y `header_included`; por default el `EmbeddedResource` se **omite** del response y el archivo lleva un header `SET CATALOG <db>;` (ver § 29).
- **CLI**: `nz-mcp edit-profile` actualiza campos de un perfil existente (sin password).

## Modos de permiso (recordatorio)

Cada tool declara el `mode` mínimo que requiere. El perfil activo define el `mode` otorgado. Si el perfil no alcanza, la tool falla con `PermissionDeniedError`.

| Modo otorgado al perfil | Tools permitidas |
|---|---|
| `read` | solo `read` |
| `write` | `read` + `write` |
| `admin` | `read` + `write` + `ddl` |

## Catálogo v0.1 (51 tools registradas)

> Si quieres añadir una tool nueva, lee primero [`../standards/maintainability.md`](../standards/maintainability.md) y abre un ADR. El catálogo está congelado para v0.1.

### 🔵 Lectura (`mode: read`)

#### 1. `nz_query_select`

Ejecuta una query `SELECT` validada por `sql_guard` contra el perfil activo.

| Input | Tipo | Descripción |
|---|---|---|
| `sql` | string (required) | Query SQL. Debe ser `SELECT` o `WITH ... SELECT`. |
| `max_rows` | int (default: perfil, cap 1000) | Número máximo de filas. Se inyecta como `LIMIT` si no está presente. |
| `timeout_s` | int (default: perfil, cap 300) | Timeout de ejecución. |

**Output**:
```json
{
  "columns": [
    {"name": "NOMBRE", "type": "varchar(10)"},
    {"name": "IMPDESEMBOLSADO", "type": "numeric(14,2)"},
    {"name": "TOTAL", "type": "bigint"}
  ],
  "rows": [["ANA", 12345678.9, 37466]],
  "row_count": 100,
  "truncated": false,
  "duration_ms": 243,
  "hint": null
}
```

**Reglas**:
- `columns[].type` es el nombre del tipo SQL y, cuando el driver lo expone, **incluye precisión/escala o longitud**: `numeric(14,2)`, `varchar(10)`, `char(1)`, `nvarchar(5)`. Si el tipo no tiene modificador declarado, se devuelve solo el nombre base (`numeric`, `varchar`). El modificador se decodifica del `type_modifier` del protocolo (Netezza usa un offset de cabecera varlena de 16 bytes); `nz_describe_table` sigue siendo la fuente de la definición declarada de una tabla.
- **Serialización de escalares** (misma regla en `nz_query_select` y `nz_table_sample`): `numeric`/`decimal` → número JSON (`int` si es entero, `float` si tiene fracción; valores que exceden la precisión de un `double` pueden redondearse); tipos enteros (incluido `byteint`) → número JSON; `date`/`time`/`timestamp` → string ISO; `bool` → booleano JSON; `NULL` → `null`.
- El OID `18` mapea a `char` (columna `CONTYPE` de los catálogos `_V_RELATION_KEYDATA`), cerrando el residuo de #271 (issue #298).

**Errores**: `GuardRejectedError`, `QueryTimeoutError`, `ConnectionError`, `ResultTooLargeError`.

---

#### 2. `nz_explain`

Devuelve el plan de ejecución de una query sin ejecutarla.

| Input | Tipo | Descripción |
|---|---|---|
| `sql` | string (required) | Sentencia a analizar (`SELECT` / `WITH … SELECT`, o `SHOW …` cuando el dialecto la parsea como comando de solo lectura). |
| `verbose` | bool (default: false) | `EXPLAIN VERBOSE` vs `EXPLAIN`. |

**Output**: `{ "plan": "...texto del plan..." }`

---

#### 3. `nz_list_databases`

Lista bases de datos visibles para el usuario del perfil.

| Input | Tipo | Descripción |
|---|---|---|
| `pattern` | string (optional) | Filtro tipo `LIKE` sobre el nombre. Match case-insensitive (los nombres del catálogo se normalizan a mayúsculas). |
| `max_rows` | int (optional, 1..1000) | Máximo de bases de datos devueltas. Default = `max_rows_default` del perfil (100); siempre acotado a `MAX_ROWS_CAP` (1000). |

**Output**:
```json
{
  "databases": [{"name": "DEV", "owner": "ADMIN"}],
  "truncated": false,
  "hint": null,
  "duration_ms": 42
}
```

`truncated` + `hint` cuando hay más bases de datos que `max_rows` (mismo patrón que `nz_list_procedures`, ADR 0018).

---

#### 4. `nz_list_schemas`

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | BD a inspeccionar (identificador validado para interpolación `<BD>..`). |
| `pattern` | string (optional) | Filtro tipo `LIKE` sobre el nombre de schema. Match case-insensitive. |
| `max_rows` | int (optional, 1..1000) | Máximo de esquemas devueltos. Default = `max_rows_default` del perfil (100); siempre acotado a `MAX_ROWS_CAP` (1000). |

**Output**: `{ "schemas": [{"name": "PUBLIC", "owner": "ADMIN"}], "truncated": false, "hint": null, "duration_ms": 35 }`

`truncated` + `hint` cuando la BD tiene más esquemas que `max_rows` (mismo patrón que `nz_list_procedures`, ADR 0018).

---

#### 5. `nz_list_tables`

Lista **tablas** (base y/o externas; no vistas, no procedimientos). Para vistas usar `nz_list_views`, para procedimientos `nz_list_procedures`.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `pattern` | string (optional) | Filtro `LIKE` por nombre. Match case-insensitive. |
| `object_type` | `"TABLE"` \| `"EXTERNAL TABLE"` \| `"ALL"` (default: `"TABLE"`) | Filtra por `OBJTYPE` real del catálogo. `ALL` incluye tablas base y externas (issue #295). |
| `max_rows` | int (optional, 1..1000) | Máximo de tablas devueltas. Default = `max_rows_default` del perfil (100); siempre acotado a `MAX_ROWS_CAP` (1000). |

**Output** (solo `name` y `kind`; el conteo de filas va en `nz_table_stats`):

```json
{
  "tables": [
    {"name": "CUSTOMERS", "kind": "TABLE"},
    {"name": "STG_S3_ORDERS", "kind": "EXTERNAL TABLE"}
  ],
  "truncated": false,
  "hint": null,
  "duration_ms": 28
}
```

`kind` refleja el `OBJTYPE` real de cada fila (`TABLE` o `EXTERNAL TABLE`), no un valor fijo.
`truncated` + `hint` cuando el esquema tiene más tablas que `max_rows` (mismo patrón que `nz_list_procedures`, ADR 0018; issue #305).

---

#### 6. `nz_describe_table`

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | Se **ignora** cuando `table` es una vista de catálogo `_V_*`. |
| `table` | string (required) | Tabla, tabla externa, vista, o vista de catálogo `_V_*` (p. ej. `_V_RELATION_COLUMN`). |

Funciona con tablas, tablas externas y vistas: `kind` refleja el tipo real (issue #295). `distribution` solo aparece cuando `kind` es `TABLE` o `EXTERNAL TABLE`; se omite (no aparece la clave) para vistas, porque Netezza no distribuye vistas.

Las **vistas de catálogo** (`_V_*`, p. ej. `_V_RELATION_COLUMN`, `_V_SESSION`) se resuelven en `DEFINITION_SCHEMA`; el `schema` del input se ignora para esos nombres (issue #315). Así un DE puede descubrir las columnas de las vistas de sistema antes de consultarlas.

**Output** (tabla base):
```json
{
  "name": "CUSTOMERS",
  "kind": "TABLE",
  "columns": [
    {"name": "ID", "type": "INTEGER", "nullable": false, "default": null}
  ],
  "distribution": {"type": "HASH", "columns": ["ID"]},
  "organized_on": [],
  "primary_key": ["ID"],
  "foreign_keys": [],
  "duration_ms": 2100
}
```

**Output** (vista, sin `distribution`):
```json
{
  "name": "V_MODELOVERSION",
  "kind": "VIEW",
  "columns": [
    {"name": "ID", "type": "INTEGER", "nullable": false, "default": null}
  ],
  "organized_on": [],
  "primary_key": [],
  "foreign_keys": [],
  "duration_ms": 1800
}
```

---

#### 7. `nz_table_sample`

Devuelve una muestra pequeña (10 filas) para entender el shape. El `database` del input **debe coincidir** con el de la conexión del perfil activo (muestreo vía `SELECT` en la sesión).

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | Debe ser el de la conexión del perfil. |
| `schema` | string (required) | |
| `table` | string (required) | |
| `rows` | int (default 10, cap 50) | |
| `where` | string (optional, max 2048) | Predicado SQL crudo para una muestra dirigida (p. ej. `FECDESEMBOLSO >= '2026-01-01'`). |
| `order_by` | string (optional, max 2048) | Fragmento `ORDER BY` crudo para una muestra reproducible (p. ej. `FECDESEMBOLSO DESC, ID`). |

**Output**: mismo formato que `nz_query_select` (incl. `columns`, `rows`, `row_count`, `truncated`, `duration_ms`, `hint`).

**Reglas**:
- `where` y `order_by` son **fragmentos SQL crudos**, no identificadores. La sentencia compuesta (`SELECT * FROM schema.table [WHERE …] [ORDER BY …]`) se valida entera con `sql_guard.validate(mode="read")`: se rechazan sentencias apiladas (`STACKED_NOT_ALLOWED`), tipos que no sean `SELECT` y CTEs con mutación. Un fragmento inválido o no read-only → `GUARD_REJECTED`.
- El `LIMIT` se inyecta/acota al final con el cap `rows` (si el fragmento ya trae `LIMIT`, se reescribe a `rows` si es mayor).
- El guard de misma-BD y el cap `rows` siguen intactos.

---

#### 8. `nz_table_stats`

Estadísticas agregadas desde `_V_TABLE` y `_V_TABLE_STORAGE_STAT` (reltuples, bytes almacenados, skew, creación).

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `table` | string (required) | |

**Output**:
```json
{
  "row_count": 1200000,
  "size_bytes_used": 600000000,
  "size_used_human": "572.2 MiB",
  "size_bytes_allocated": 800000000,
  "size_allocated_human": "762.9 MiB",
  "skew": 1.02,
  "skew_class": "moderate",
  "stats_last_analyzed": "2024-03-12T10:00:00+00:00",
  "table_created": "2025-01-10T00:00:00+00:00",
  "duration_ms": 4000
}
```

`table_created`: timestamp ISO-8601 (UTC) desde `_V_TABLE.CREATEDATE`; convierte epoch entero o string si el driver no devuelve un `datetime`.

---

#### 9. `nz_get_table_ddl`

Devuelve el DDL `CREATE TABLE` reconstruido (columnas, tipos, distribución, constraints opcionales). **No** usa `SHOW TABLE` en el servidor: se arman claves y metadatos desde catálogos.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `table` | string (required) | |
| `include_constraints` | bool (default: true) | Incluir PK/FK. |

**Output**:
```json
{
  "ddl": "CREATE TABLE PUBLIC.CUSTOMERS (\n  ID INTEGER NOT NULL,\n  ...\n)\nDISTRIBUTE ON HASH (ID);",
  "reconstructed": true,
  "notes": ["…", "…", "…"],
  "duration_ms": 120
}
```

Implementación: reconstruir desde `_v_relation_column` + `_v_table_dist_map` + `_v_relation_keydata` (misma base que `nz_describe_table`).

---

#### 10. `nz_list_views`

Lista vistas (solo vistas) en un schema.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `pattern` | string (optional) | Filtro `LIKE`. Match case-insensitive. |
| `max_rows` | int (optional, 1..1000) | Máximo de vistas devueltas. Default = `max_rows_default` del perfil (100); siempre acotado a `MAX_ROWS_CAP` (1000). |

**Output**:
```json
{
  "views": [{"name": "VW_ACTIVE_CUSTOMERS", "owner": "ADMIN", "created_at": "2025-08-12T14:30:00+00:00"}],
  "truncated": false,
  "hint": null,
  "duration_ms": 31
}
```

`created_at`: timestamp ISO-8601 (UTC) de creación de la vista desde `_V_VIEW.CREATEDATE`; `null` si el driver no devuelve el dato.

`truncated` + `hint` cuando el esquema tiene más vistas que `max_rows` (mismo patrón que `nz_list_procedures`, ADR 0018; issue #305).

Source: `_v_view`.

---

#### 11. `nz_get_view_ddl`

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `view` | string (required) | |

**Output**:
```json
{
  "ddl": "CREATE OR REPLACE VIEW DBO.VW_X AS\nSELECT ... FROM ...",
  "duration_ms": 55
}
```

`ddl` is a complete, re-executable `CREATE OR REPLACE VIEW schema.view AS\n<body>` statement. `_V_VIEW.DEFINITION` stores only the SELECT body; the header is reconstructed by the tool. Schema and view are always uppercased in the header.

Source: `SELECT DEFINITION FROM _V_VIEW WHERE ...`.

---

#### 12. `nz_list_procedures`

Lista procedimientos almacenados.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `pattern` | string (optional) | Filtro `LIKE` por nombre. Match case-insensitive. |
| `max_rows` | int (optional, 1..1000) | Máximo de procedimientos devueltos. Default = `max_rows_default` del perfil (100); siempre acotado a `MAX_ROWS_CAP` (1000). |

**Output**:
```json
{
  "procedures": [
    {
      "name": "SP_LOAD_CUSTOMERS",
      "owner": "ADMIN",
      "language": "NZPLSQL",
      "arguments": "(VARCHAR, INTEGER)",
      "returns": "INTEGER"
    }
  ],
  "truncated": false,
  "hint": null,
  "duration_ms": 42
}
```

- `truncated` — `true` cuando el esquema tiene más procedimientos que `max_rows`; la lista se corta a `max_rows` conservando el orden del catálogo.
- `hint` — i18n (ES/EN) presente solo si `truncated`; indica el total real y cómo llegar al resto (acotar con `pattern` o subir `max_rows`).

Source: `_v_procedure`.

---

#### 13. `nz_describe_procedure`

Metadata de un SP sin devolver el cuerpo completo.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `procedure` | string (required) | |
| `signature` | string (optional) | Si hay overloads, firma de tipos exacta: `(VARCHAR, INTEGER)` o `PROCNAME(VARCHAR,INTEGER)` (el string que imprime `OVERLOAD_AMBIGUOUS`) — issue #267. |

**Output**:
```json
{
  "name": "SP_LOAD_CUSTOMERS",
  "owner": "ADMIN",
  "language": "NZPLSQL",
  "arguments": [{"name": "p_source", "type": "VARCHAR"}],
  "returns": "INTEGER",
  "created_at": "2025-08-12T...",
  "lines": 247,
  "sections_detected": ["header", "declare", "body", "exception"]
}
```

---

#### 14. `nz_get_procedure_size`

Extrae las métricas de tamaño (bytes y líneas, en sus variantes `raw` y `clean`) y detecta las secciones lógicas de un SP sin retornar su cuerpo completo. Ideal para token budgeting previo a descargar DDLs gigantes.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `procedure` | string (required) | |
| `signature` | string (optional) | Firma de tipos del overload; ver formatos aceptados en `nz_describe_procedure`. |

**Output**:
```json
{
  "name": "SP_LOAD_CUSTOMERS",
  "signature": "SP_LOAD_CUSTOMERS(VARCHAR)",
  "size_bytes_raw": 4200,
  "size_bytes_clean": 3800,
  "lines_raw": 247,
  "lines_clean": 210,
  "sections_detected": ["header", "declare", "body", "exception"],
  "duration_ms": 15
}
```

---

#### 15. `nz_get_procedure_ddl`

Devuelve el DDL completo (`CREATE OR REPLACE PROCEDURE ...`).

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `procedure` | string (required) | |
| `signature` | string (optional) | Para overloads; ver formatos aceptados en `nz_describe_procedure`. |
| `max_bytes` | int (optional, 1024..204800, default 102400) | Tope duro en bytes UTF-8 del `ddl` devuelto. Se corta en frontera de línea. |
| `variant` | `"raw"` \| `"clean"` (default `"raw"`) | `raw` devuelve el source tal como vive en `_v_procedure` (comentarios incluidos). `clean` elimina comentarios de línea (`--`) y de bloque (`/* … */`) fuera de literales de cadena y de identificadores entrecomillados — optimiza tokens para razonamiento IA. Default `raw` preserva back-compat. |

**Output**:
```json
{
  "ddl": "CREATE OR REPLACE PROCEDURE PUBLIC.SP_X(...) ...",
  "size_bytes": 3800,
  "size_bytes_raw": 4200,
  "size_bytes_clean": 3800,
  "warning": null,
  "truncated": false,
  "hint": null,
  "duration_ms": 55
}
```

- `size_bytes` — byte length (UTF-8) del `ddl` **devuelto** (si `truncated=true` es el tamaño del fragmento, no del DDL completo).
- `size_bytes_raw` y `size_bytes_clean` — tamaño del DDL **completo** en ambas variantes, siempre presentes independientemente del `variant`; permiten al cliente decidir la variante y presupuestar tokens antes de cargar el cuerpo.
- `truncated` — `true` cuando el DDL completo supera `max_bytes` y se devolvió solo un prefijo.
- `hint` — i18n (ES/EN) presente solo si `truncated`; remite a `nz_get_procedure_size` y a `nz_get_procedure_section` con `section="range"`, `from_line` y `to_line` concretos (bloques de 500 líneas, numeración de `PROCEDURESOURCE`).
- `warning` — presente si el texto devuelto supera ~100 KB; solo puede ocurrir si el caller sube `max_bytes` por encima del default.

Con `variant="clean"` y DDL por encima del tope, el recorte se calcula sobre el prefijo **raw** para que `from_line` siga siendo válido contra `PROCEDURESOURCE`; el texto devuelto puede quedar por debajo de `max_bytes` (ADR 0018).

Source: `_v_procedure.PROCEDURESOURCE` + `PROCEDURESIGNATURE`.

---

#### 16. `nz_get_procedure_section`

Extrae una sección específica de un SP (útil para evitar gastar tokens en SPs largos).

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `procedure` | string (required) | |
| `signature` | string (optional) | Firma de tipos del overload; ver formatos aceptados en `nz_describe_procedure`. |
| `section` | enum: `header` \| `declare` \| `body` \| `exception` \| `range` (required) | |
| `from_line` | int (required if `section: range`) | 1-indexed. |
| `to_line` | int (required if `section: range`) | inclusive, cap 500 líneas. |

**Output**:
```json
{
  "section": "body",
  "from_line": 12,
  "to_line": 198,
  "content": "BEGIN ... END;",
  "truncated": false
}
```

Implementación: parser ligero NZPLSQL en `catalog/procedures.py` (basado en marcadores `BEGIN_PROC`, `DECLARE`, `BEGIN`, `EXCEPTION`, `END`). Si la sección pedida no existe → `SECTION_NOT_FOUND`.

---

#### 17. `nz_get_procedure_table_logic`

Aísla la lógica de **una** tabla intermedia dentro de un SP: devuelve los `CREATE [TEMP] TABLE … AS …` y/o `INSERT INTO …` que la producen o pueblan, ya con comentarios stripped y terminados en `;`. Útil para responder *"¿cómo se calcula `TT_X`?"* sin pagar tokens por las otras tablas del SP.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `procedure` | string (required) | |
| `signature` | string (optional) | Para overloads; ver formatos aceptados en `nz_describe_procedure`. |
| `table` | string (required) | Nombre simple de la tabla (case-insensitive). No se aceptan `schema.table` — la lógica es interna al SP. |
| `kinds` | array of `"create"` \| `"insert"` \| `"drop"` \| `"truncate"` \| `"update"` \| `"delete"` \| `"merge"` (default `["create", "insert"]`) | Filtra los tipos de statement a incluir. El default mantiene la cobertura v1 (CREATE/INSERT) por back-compat; los cinco verbos extra (`drop`/`truncate`/`update`/`delete`/`merge`) son opt-in y reflejan los mismos writes que cuenta `nz_find_table_references` (issue #120). |

**Output**:
```json
{
  "table": "TT_OBLIGACIONESCLIENTES",
  "statements": [
    {
      "kind": "CREATE TEMP TABLE",
      "sql": "CREATE TEMP TABLE TT_OBLIGACIONESCLIENTES AS SELECT ...;",
      "line_start": 142,
      "line_end": 168,
      "size_bytes": 812
    }
  ],
  "count": 1,
  "not_found": false,
  "duration_ms": 12
}
```

- `kind` ∈ `"CREATE TABLE"` | `"CREATE TEMP TABLE"` | `"INSERT INTO"` | `"DROP TABLE"` | `"TRUNCATE TABLE"` | `"UPDATE"` | `"DELETE FROM"` | `"MERGE INTO"`. SQL dinámico (`EXECUTE IMMEDIATE`) sigue **fuera de alcance**.
- `sql` viene sin comentarios (`--`, `/* */`); strings (`'a;b'`) e identificadores entre comillas (`"a;b"`) se preservan.
- `line_start` / `line_end` apuntan al cuerpo **crudo** original (con comentarios) para auditoría.
- Si la tabla solo aparece como `FROM`/`JOIN` y nunca como target → `count = 0`, `not_found = true`. Para análisis inverso usar la tool de referencias.
- Cap total de respuesta: 200 KB → `RESPONSE_TOO_LARGE` (sugiere filtrar por `kinds` o usar `nz_get_procedure_section`).

Implementación: `iter_statements` (boundary `;` consciente de strings y comentarios) + `extract_create_or_insert_targeting` en `catalog/nzplsql_parser.py`, reutilizando `strip_comments` (#105). Ver [`../adr/0011-tool-procedure-table-logic.md`](../adr/0011-tool-procedure-table-logic.md).

---

#### 18. `nz_find_table_references`

Análisis **inverso** de impacto: dado `(database, schema, table)`, devuelve los SPs del schema que **leen** o **escriben** esa tabla, con cuentas separadas. Para responder *"¿quién toca `T_X`?"* sin descargar todos los DDL del schema. Para análisis **directo** dentro de un único SP (cómo se construye `T_X` ahí dentro) usar `nz_get_procedure_table_logic`.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | BD donde están los SPs a escanear. |
| `schema` | string (required) | Schema a escanear (sin recursividad). |
| `table` | string (required) | Nombre de la tabla a buscar (case-insensitive). |
| `table_database` | string (optional) | Filtra referencias prefijadas con esta BD; si se omite, acepta cualquier BD o sin prefijo. |
| `table_schema` | string (optional) | Análogo a `table_database`. |
| `pattern` | string (optional) | Filtro `LIKE` sobre el nombre del SP para acotar el escaneo. Match case-insensitive. |
| `timeout_s` | int (optional, `1..300`) | Opt-in. Fija el timeout de socket de la descarga en lote **y** un deadline para el escaneo en proceso. Si se omite, manda el timeout de socket del perfil activo y el escaneo no tiene deadline (comportamiento previo a #308). Si el deadline salta a mitad de escaneo, se devuelven las referencias ya encontradas con `timed_out: true`. |
| `max_procedures` | int (optional, `1..5000`) | Tope del universo a escanear. Default: `5000`. Se comprueba con un **pre-conteo barato** (solo nombres, sin `PROCEDURESOURCE`), así que superarlo falla rápido con `INPUT_TOO_BROAD` sin pagar la descarga completa ni devolver un parcial silencioso. |

**Output**:
```json
{
  "references": [
    {
      "procedure_name": "PI_DEUDAINGRESOS",
      "signature": "PI_DEUDAINGRESOS(DATE)",
      "usage": "both",
      "occurrences_read": 3,
      "occurrences_write": 1,
      "last_altered": "2026-04-20 09:15:00"
    }
  ],
  "scanned_count": 142,
  "match_count": 1,
  "truncated": false,
  "timed_out": false,
  "hint": null,
  "duration_ms": 820
}
```

- `usage` ∈ `"read"` | `"write"` | `"both"`. `both` cuando el mismo SP tiene ambas operaciones contra la tabla.
- **Detección read**: `FROM <tabla>`, `JOIN <tabla>` (incluye `LEFT`/`RIGHT`/`INNER`/`FULL`/`CROSS` y opcional `OUTER`), `USING (<tabla>)`.
- **Detección write**: `INSERT INTO <tabla>`, `UPDATE <tabla>`, `DELETE FROM <tabla>`, `MERGE INTO <tabla>`, `TRUNCATE TABLE <tabla>`, `DROP TABLE [IF EXISTS] <tabla>`, `CREATE [TEMP|TEMPORARY] TABLE [IF NOT EXISTS] <tabla>` (CTAS estándar), y `... INTO <tabla>` (cubre `SELECT INTO`).
- Match case-insensitive sobre el nombre, con respeto de límites de token (`Foo` no engancha `FooBar`). Acepta `tabla`, `schema.tabla`, `bd.schema.tabla` y la sintaxis Netezza `bd..tabla`.
- Comentarios (`--`, `/* */`) y literales `'…'` se filtran antes del scan.
- **Caps y coste** (issue #308):
  - Hard cap: `scanned_count <= max_procedures` (default `5000`). Si el `pattern` no acota suficiente → `INPUT_TOO_BROAD` con sugerencia de usar `pattern`. Con `max_procedures` explícito, el rechazo llega por pre-conteo, **antes** de la descarga en lote.
  - Soft cap: `references` truncadas a 1000 entradas, ordenadas desc por `occurrences_read + occurrences_write` (desempate por nombre); en ese caso `truncated: true`.
  - `timeout_s` es opt-in: fija el timeout de socket de la descarga y un deadline para el escaneo. Si el deadline salta a mitad de escaneo, se devuelven las referencias ya encontradas con `timed_out: true` (un análisis de impacto parcial sigue siendo útil si el cliente sabe que lo es). Si el socket expira durante la descarga, la llamada falla con `QUERY_TIMEOUT` y un `hint` para acotar. Omitirlo conserva el comportamiento previo — timeout de socket del perfil y sin deadline — para no convertir un escaneo ancho normal en un parcial.
  - `hint`: presente (y localizado) cuando el universo escaneado alcanza el umbral `200` procedimientos (`HINT.FIND_TABLE_REFERENCES_LARGE_SCAN`, sugiere `pattern`/`max_procedures`) o cuando `timed_out` es `true` (`HINT.FIND_TABLE_REFERENCES_TIMEOUT`). `null` en escaneos pequeños.
- **Out of scope v1**: vistas (`_v_view.DEFINITION`), dynamic SQL (`EXECUTE IMMEDIATE 'INSERT INTO ' || …`), análisis de columnas, cross-schema/cross-database, exportación a archivo, caché persistente de referencias. Documentado en [`../adr/0012-tool-find-table-references.md`](../adr/0012-tool-find-table-references.md).

Implementación: una sola query a `_v_procedure` (mismo helper que `nz_get_procedures_ddl_batch`), seguida de `iter_statements` + `iter_table_references_in_statement` en `catalog/nzplsql_parser.py`.

---

#### 19. `nz_get_procedures_ddl_batch`

Obtiene los DDL completos de todos los procedimientos almacenados de un schema en un solo paso. Útil para indexación masiva sin ejecutar cientos de queries individuales.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `pattern` | string (optional) | Filtro tipo `LIKE` sobre el nombre. Match case-insensitive. |

**Output**:
```json
{
  "procedures": [
    {
      "name": "SP_CALCULAR_SALDO",
      "owner": "ADMIN",
      "arguments": "(P_CUENTA INTEGER, P_FECHA DATE)",
      "returns": "INTEGER",
      "ddl": "CREATE OR REPLACE PROCEDURE ...",
      "signature": "SP_CALCULAR_SALDO(INTEGER, DATE)",
      "last_altered": "2026-04-15 10:30:00",
      "size_bytes": 4523
    }
  ],
  "count": 1,
  "total_size_bytes": 4523,
  "warning": null,
  "duration_ms": 1250
}
```

Implementación: usa una sola query al catálogo `_V_PROCEDURE` por schema. Emite warning si un DDL supera ~100 KB o si el total supera ~1 MB, pero no trunca.

---

### 🟡 Escritura (`mode: write`)

> Todas requieren `NZ_ALLOW_WRITE=true` implícito por `mode: write` o superior en el perfil.

#### 20. `nz_insert`

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `table` | string (required) | |
| `rows` | array of objects (required) | Cada objeto es `{columna: valor}`. |
| `on_conflict` | enum: `error` (default `error`) | Único valor admitido. `skip` se eliminó: Netezza no impone `UNIQUE` ni `PRIMARY KEY`, así que un `INSERT` duplicado nunca falla y no había nada que saltar (ADR 0025). Para insertar solo lo que falta, usa `nz_insert_select` con un anti-join `WHERE NOT EXISTS (...)`. |
| `dry_run` | bool (default **true**) | Valida el `INSERT` sin ejecutarlo; devuelve `would_insert`. |
| `confirm` | bool (**required if** `dry_run=false`) | Debe ser `true` para ejecutar cuando `dry_run=false`. |

**Output** (dry-run `true`): `{ "inserted": 0, "would_insert": N, "dry_run": true, "confirm_required": true, "duration_ms": 0 }`

**Output** (ejecución real): `{ "inserted": N, "duration_ms": T, "dry_run": false }`

Si `dry_run=false` sin `confirm=true` → código estable `CONFIRM_REQUIRED`.

Implementación: una única sentencia parametrizada `INSERT INTO ... (cols) SELECT ? ... UNION ALL SELECT ? ...` (Netezza rechaza las listas `VALUES` multi-fila, issue #133). **Prohibido** construir SQL por concatenación de strings de valores (identificadores validados con el validador de catálogo).

---

#### 21. `nz_update`

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `table` | string (required) | |
| `set` | object (required) | Pares columna→valor a setear. |
| `where` | string (required) | Predicado WHERE. **No vacío**. |
| `dry_run` | bool (default true) | Ejecuta `SELECT COUNT(*) WHERE ...` primero y pide `confirm: true` para aplicar. |
| `confirm` | bool (default false) | Requerido si `dry_run: false`. |
| `confirm_full_table` | bool (default false) | Declara que un `WHERE` siempre verdadero (`1=1`, `TRUE`, …) es intencionado y debe afectar a **todas** las filas. |

**Output** (dry-run `true`): `{ "updated": 0, "would_update": N, "dry_run": true, "confirm_required": true, "duration_ms": T }`

**Output** (ejecución real): `{ "updated": N, "duration_ms": T, "dry_run": false }`

**Regla de seguridad**: `sql_guard` rechaza `UPDATE` sin `WHERE` y, salvo
`confirm_full_table: true`, también con un `WHERE` que se pliega a verdadero
(código `WHERE_ALWAYS_TRUE`; alcance exacto y límites en
[`../adr/0020-sql-guard-tautological-where.md`](../adr/0020-sql-guard-tautological-where.md)).

---

#### 22. `nz_delete`

Mismo patrón que `nz_update` con `where` obligatorio, `dry_run` default `true` y
`confirm_full_table` default `false`.

**Output** (dry-run `true`): `{ "deleted": 0, "would_delete": N, "dry_run": true, "confirm_required": true, "duration_ms": T }`

**Output** (ejecución real): `{ "deleted": N, "duration_ms": T, "dry_run": false }`

Si `dry_run=false` sin `confirm=true` → código estable `CONFIRM_REQUIRED`.

---

### 🔴 DDL (`mode: admin`)

#### 23. `nz_create_table`

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `table` | string (required) | |
| `columns` | array (required) | `{name, type, nullable, default}` |
| `distribution` | object (optional) | `{type: HASH\|RANDOM, columns: [...]}` |
| `organized_on` | array (optional) | |
| `if_not_exists` | bool (default true) | |
| `dry_run` | bool (default **true**) | Si `true`, solo devuelve el DDL que se ejecutaría. |
| `confirm` | bool (**required if** `dry_run=false`) | Debe ser `true` para ejecutar cuando `dry_run=false`. |

**Output** (dry-run `true`): `{ "dry_run": true, "ddl_to_execute": "...", "executed": false, "duration_ms": 0 }`

**Output** (ejecución real): `{ "dry_run": false, "ddl_to_execute": "...", "executed": true, "duration_ms": T }`

Si `dry_run=false` sin `confirm=true` → código estable `CONFIRM_REQUIRED`.

**Reglas**:
- Guarda de entorno `assert_env_safe`: si la BD del perfil activo **no** empieza con `PROD_`, cualquier identificador `PROD_*` en el DDL (incluido en `dry_run`) → `GUARD_REJECTED` código `PROD_REF_IN_NONPROD` (issue #278).

---

#### 24. `nz_truncate`

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `table` | string (required) | |
| `confirm` | bool (**required**, no default) | Debe venir `true` explícitamente. |

**Output**: `{ "truncated": true, "duration_ms": T }`

**Reglas**:
- Guarda de entorno `assert_env_safe`: si la BD del perfil activo **no** empieza con `PROD_`, cualquier identificador `PROD_*` en el statement → `GUARD_REJECTED` código `PROD_REF_IN_NONPROD` (issue #278).

---

#### 25. `nz_drop_table`

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `table` | string (required) | |
| `confirm` | bool (**required**, no default) | |
| `if_exists` | bool (default true) | Emite sintaxis Netezza ``DROP TABLE schema.table IF EXISTS`` (sufijo). |

**Output**: `{ "dropped": true }`

**Reglas**:
- Guarda de entorno `assert_env_safe`: si la BD del perfil activo **no** empieza con `PROD_`, cualquier identificador `PROD_*` en el statement → `GUARD_REJECTED` código `PROD_REF_IN_NONPROD` (issue #278).

---

#### 26. `nz_clone_procedure`

Clona un procedimiento almacenado de un origen a un destino (otro database/schema o renombrado).

| Input | Tipo | Descripción |
|---|---|---|
| `source_database` | string (required) | |
| `source_schema` | string (required) | |
| `source_procedure` | string (required) | |
| `source_signature` | string (optional) | Para overloads; ver formatos aceptados en `nz_describe_procedure`. |
| `target_database` | string (required) | Puede coincidir con `source_database`. |
| `target_schema` | string (required) | |
| `target_procedure` | string (optional) | Si se omite, conserva nombre del origen. |
| `replace_if_exists` | bool (default false) | Si `true`, emite `CREATE OR REPLACE`. |
| `transformations` | array (optional) | Reemplazos sobre el cuerpo: `[{from, to, regex: bool}]`. Limitado a < 20. |
| `dry_run` | bool (default true) | Si `true`, solo devuelve el DDL final que se ejecutaría. |
| `confirm` | bool (**required if** `dry_run=false`) | |
| `echo_sql` | bool (default **true**) | Si `false`, la respuesta de ejecución real omite `ddl_to_execute` (queda `null`); en `dry_run` siempre se devuelve el DDL como preview. |

**Output**:
```json
{
  "dry_run": true,
  "ddl_to_execute": "CREATE OR REPLACE PROCEDURE TARGET_DB.PUBLIC.SP_X(...) ...",
  "executed": false,
  "warnings": ["body references TABLE SOURCE_DB.PUBLIC.X — verify it exists in target"]
}
```

**Output** (ejecución real con `echo_sql=false`):
```json
{
  "dry_run": false,
  "ddl_to_execute": null,
  "executed": true,
  "warnings": [],
  "duration_ms": 42
}
```

**Reglas**:
- Si `target_database == source_database` y `target_procedure` igual → debe `replace_if_exists=true` o falla con `PROCEDURE_ALREADY_EXISTS`.
- Detección heurística de referencias cross-DB (warnings, no bloqueo).
- Toda transformación textual se aplica al **body**, nunca al header firmado.
- Auditoría: log estructurado con `source_*`, `target_*`, `ddl_hash`.
- `echo_sql` controla **solo** la ejecución real: con `false`, `ddl_to_execute` queda `null` y la respuesta se reduce a metadatos (`executed`, `warnings`, `duration_ms`), para clonar en lote sin arrastrar el DDL completo al contexto. En `dry_run` el DDL se devuelve **siempre**, porque el preview es el objetivo de ese modo.

---

### ⚪ Sesión

#### 27. `nz_current_profile`

Sin inputs.

**Output**:
```json
{
  "profile": "prod",
  "mode": "read",
  "host": "nz.example.com",
  "database_default": "DEV",
  "user": "svc_claude",
  "available_profiles": ["dev", "prod"]
}
```

No incluye password ni secretos.

---

#### 28. `nz_switch_profile`

| Input | Tipo | Descripción |
|---|---|---|
| `profile` | string (required) | Nombre del perfil definido en `profiles.toml`. |

**Output**: `{ "switched_to": "dev", "mode": "read" }` — también persiste `active = …` en `profiles.toml` para procesos nuevos.

**Errores**: si el perfil no existe, `PROFILE_NOT_FOUND` con `context.available_profiles` (y mensajes i18n con la lista).

**Regla crítica**: cambiar de perfil **nunca** eleva el `mode` por encima del configurado en `profiles.toml`. La IA no puede subir privilegios; solo puede moverse entre perfiles preconfigurados por el humano.

---

#### 29. `nz_export_ddl`

Unifica la obtención de DDL de **tabla**, **vista** o **procedimiento** y lo devuelve como **resultado MCP nativo**: bloque **resource** embebido (`mimeType: text/sql`, URI estable `nz-mcp://ddl/...`) más un bloque **text** con resumen. Pensado para clientes que muestran tarjeta de recurso / copia (p. ej. Claude Desktop). Delega en la misma lógica de catálogo que `nz_get_*_ddl`.

Opcionalmente persiste el DDL al filesystem del servidor MCP cuando se pasa `output_path` (ver `docs/adr/0013-export-ddl-output-path.md`). Por **default** el archivo escrito incluye un header `-- Database/Schema/Object/Exported …` seguido de `SET CATALOG <db>;` para que sea auto-contenido y re-ejecutable; el response **omite** el bloque resource para evitar el cap collision (~100 KB) cuando el DDL es grande, y reporta un `preview` con las primeras 10 líneas del archivo. Dos parámetros invierten ese comportamiento si el caller los necesita (issue #129).

| Input | Tipo | Descripción |
|---|---|---|
| `object_type` | enum: `table` \| `view` \| `procedure` (required) | |
| `database` | string (required) | |
| `schema` | string (required) | |
| `name` | string (required) | Nombre de tabla, vista o procedimiento. |
| `signature` | string (optional) | Solo procedimientos: firma/overload; ver formatos aceptados en `nz_describe_procedure`. |
| `include_constraints` | bool (default `true`) | Solo tablas: igual que `nz_get_table_ddl`. |
| `output_path` | string (optional) | Path absoluto en el host del MCP server donde escribir el DDL. Política: sin `..`, sin `~`, sin caracteres de control; carpeta padre debe existir; archivo no debe existir salvo `overwrite=true`. En POSIX el archivo se crea con `0600`; en Windows hereda ACL del padre (issue #127). |
| `overwrite` | bool (default `false`) | Si `true`, sobrescribe `output_path` cuando ya existe. |
| `include_resource_in_response` | bool (default `false`) | Sólo aplica cuando `output_path` está presente. Default `false`: el bloque resource se **omite** del response (sólo `TextContent` summary + `meta`) para evitar exceder el cap MCP con DDLs grandes. `true` restablece la forma anterior (resource + path); el caller asume el riesgo de truncamiento. |
| `include_header` | bool (default `true`) | Sólo aplica cuando `output_path` está presente. Default `true`: prepende un header SQL (`-- Database/Schema/Object/Exported …` + `SET CATALOG <db>;`) al archivo para que sea auto-contenido y re-ejecutable. `false` escribe el DDL byte-idéntico al `text` del resource. |

**Output exitoso**: los bloques MCP viajan en `content` (EmbeddedResource del DDL + TextContent de resumen) y `structuredContent` lleva únicamente `meta`, sin re-serializar los bloques (ver [ADR 0019](../adr/0019-sin-output-schema.md)). `meta` contiene los metadatos: `object_type`, `database`, `schema`, `name`, `resource_uri`, `duration_ms`, y según tipo `reconstructed`/`notes`, `size_bytes`/`warning`, etc. Cuando `output_path` se proveyó y la escritura tuvo éxito, `meta` añade:

- `output_path`: ruta absoluta del archivo escrito.
- `bytes_written`: longitud en bytes del payload UTF-8 escrito (incluye el header cuando `include_header=true`).
- `sha256`: digest SHA-256 hexadecimal del archivo en disco. Cuando `include_header=true` cubre header + DDL; cuando `include_header=false` coincide con el digest del `text` del resource. **El archivo es la fuente de verdad** (ADR 0013, revisión 2026-05-08).
- `preview`: primeras 10 líneas del archivo, sólo cuando `include_resource_in_response=false` (default con `output_path`). Indicador bounded para que el LLM razone sobre el contenido sin re-leer el archivo.
- `resource_in_response`: `true` cuando el response incluyó el bloque resource; `false` cuando se omitió. `null` si no se pasó `output_path`.
- `header_included`: `true` cuando el archivo lleva el header SET CATALOG; `false` cuando no. `null` si no se pasó `output_path`.

Si `output_path` no se especifica, los seis campos (`output_path`, `bytes_written`, `sha256`, `preview`, `resource_in_response`, `header_included`) vuelven `null` y el response mantiene la forma original (resource + summary).

**Errores**: cuando `output_path` está presente, las violaciones de policy (`..`, `~`, path relativo, control chars) y de filesystem-state (carpeta inexistente, archivo existente sin `overwrite`) se devuelven con código estable `INVALID_INPUT`; el detalle viaja en `error.context.detail`. La validación de policy ocurre **antes** de consultar Netezza.

**Ejemplo de archivo escrito (con `output_path` y defaults)**:

```sql
-- Database: PROD_ANALITICA
-- Schema:   DBO
-- Object:   procedure DBO.PI_CLIENTESTCM
-- Exported: 2026-05-08T05:30:00Z by uaipscrea1 (nz-mcp v0.1.0a0)
SET CATALOG PROD_ANALITICA;

CREATE OR REPLACE PROCEDURE DBO.PI_CLIENTESTCM(DATE, CHARACTER VARYING(20), BYTEINT)
RETURNS INTEGER
LANGUAGE NZPLSQL AS
…
```

El header sólo contiene metadata segura (BD, schema, objeto, timestamp UTC, nombre del perfil, versión nz-mcp) — nunca host, user, password ni connection string (regla inviolable 1 de `AGENTS.md`, anclado por test adversarial).

**Transporte MCP**: el servidor puede devolver `CallToolResult` con los bloques tipados en `content` (no solo JSON plano).

---

#### 30. `nz_insert_select`

`INSERT INTO schema.target [(columns)] SELECT ...` — copia masiva o multi-fila vía `UNION ALL`. El sub-`select_sql` se valida con `sql_guard` en modo `write` (solo `SELECT`); los literales van en el texto del SELECT (no parametrizados).

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `target_schema` | string (required) | |
| `target_table` | string (required) | |
| `target_columns` | array of string (optional) | Si se omite, el orden de columnas sigue la proyección del SELECT. |
| `select_sql` | string (required, max 65536) | Cuerpo `SELECT` (puede incluir `UNION ALL`). |
| `dry_run` | bool (default **true**) | Si `true`, no ejecuta; devuelve `sql_to_execute`. |
| `estimate_rows` | bool (default **false**) | Si `true` y `dry_run=true`, ejecuta `COUNT(*)` sobre el subquery (puede ser costoso). |
| `confirm` | bool (**required if** `dry_run=false`) | |

**Output (dry-run)**: `dry_run`, `sql_to_execute`, `would_insert` (solo si `estimate_rows`), `executed: false`, `duration_ms`, `warnings`, `confirm_required` cuando aplica.

**Output (ejecución)**: `dry_run: false`, `executed: true`, `inserted`, `duration_ms`, `warnings`.

---

#### 31. `nz_create_table_as`

`CREATE TABLE schema.target AS SELECT ...` con `DISTRIBUTE ON` / `ORGANIZE ON` (modo `admin`). Rechaza si el destino ya existe (catálogo). El `select_sql` se valida como `SELECT`; el núcleo `CREATE TABLE ... AS` se valida con `sql_guard`; los sufijos Netezza se añaden como plantillas con identificadores validados (igual que `nz_create_table`).

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `target_schema` | string (required) | |
| `target_table` | string (required) | No debe existir. |
| `select_sql` | string (required, max 65536) | |
| `distribution` | object (optional) | `{type: HASH\|RANDOM, columns: [...]}`; default `RANDOM`. |
| `organized_on` | array (optional) | |
| `dry_run` | bool (default **true**) | |
| `estimate_rows` | bool (default **false**) | Si `true` y `dry_run=true`, ejecuta `COUNT(*)` del subquery (puede ser costoso). |
| `confirm` | bool (**required if** `dry_run=false`) | |

**Output (dry-run)**: `dry_run`, `ddl_to_execute`, `would_create_rows` (solo si `estimate_rows`), `executed: false`, `duration_ms`.

**Output (ejecución)**: `dry_run: false`, `ddl_to_execute`, `executed: true`, `duration_ms`.

**Reglas**:
- Guarda de entorno `assert_env_safe`: si la BD del perfil activo **no** empieza con `PROD_`, cualquier identificador `PROD_*` en el DDL final (incluye el `select_sql` embebido) → `GUARD_REJECTED` código `PROD_REF_IN_NONPROD`, incluso en `dry_run` (issue #278). A diferencia de `nz_execute_ddl`, esta tool **no** tiene un `allow_prod_reads`: un `SELECT ... FROM PROD_x` legítimo (leer de producción para poblar una tabla de desarrollo) también se rechaza.

---

#### 32. `nz_execute_ddl`

Compila un `CREATE [OR REPLACE] PROCEDURE` (NZPLSQL) **completo** o un `CREATE [OR REPLACE] VIEW` provisto por el caller —inline o leído de `input_path`— contra la base de datos del **perfil activo** (modo `admin`). A diferencia de `nz_clone_procedure` (que reconstruye el DDL desde el catálogo), aquí el DDL lo escribe el usuario. El cuerpo NZPLSQL es opaco para `sql_guard` (se valida por la ruta de cabecera, igual que el clonado). Pensado para mantener SPs/vistas versionados en archivos `.sql` y compilarlos (incluida la nube `nzsaas`). Ver `docs/adr/0014-tool-execute-ddl.md`.

| Input | Tipo | Descripción |
|---|---|---|
| `sql` | string (optional) | DDL inline. Exactamente uno de `sql` / `input_path`. |
| `input_path` | string (optional) | Path absoluto en el host del MCP server. Misma política que `nz_export_ddl.output_path` (sin `..`, sin `~`, sin control chars); el archivo debe existir y pesar ≤ 1 MiB. |
| `statement_type` | enum: `procedure` \| `view` (required) | Debe coincidir con la forma del DDL: `procedure` exige el marcador `LANGUAGE NZPLSQL AS`; `view` exige `CREATE [OR REPLACE] VIEW`. |
| `dry_run` | bool (default **true**) | Si `true`, valida y devuelve `sql_to_execute` sin ejecutar. |
| `confirm` | bool (**required if** `dry_run=false`) | |
| `allow_prod_reads` | bool (default **false**) | Si `true`, **omite solo** la guarda `PROD_REF_IN_NONPROD`. El caller certifica que ya volteó todas las **escrituras** a la BD activa y que los `PROD_*` restantes son **solo lecturas**. Aplica igual en `dry_run` y en compilación real. El resto de validaciones (statement único, cabecera, modo admin, `statement_type`) siguen vigentes. |
| `echo_sql` | bool (default **true**) | Si `false`, la respuesta de ejecución real omite `sql_to_execute` (queda `null`); en `dry_run` siempre se devuelve el SQL como preview. |
| `validate_compile` | bool (default **false**) | Si `true` y `statement_type="procedure"`, tras el `CREATE` ejecuta `CALL schema.proc()` para forzar la compilación del cuerpo NZPLSQL. Un error de compilación aparece en `compile_error` y `compiled=false`; cualquier otro error (p.ej. nro. de args incorrecto) significa que el cuerpo compiló bien. Ver nota sobre efectos secundarios abajo. |

**Output** (dry-run):
```json
{
  "dry_run": true,
  "sql_to_execute": "CREATE OR REPLACE PROCEDURE DBO.PI_X(...) ... LANGUAGE NZPLSQL AS ...",
  "executed": false,
  "duration_ms": 0
}
```

**Output** (ejecución real, `statement_type="procedure"`, con `validate_compile=true` y cuerpo inválido):
```json
{
  "dry_run": false,
  "sql_to_execute": "CREATE OR REPLACE PROCEDURE ...",
  "executed": true,
  "duration_ms": 42,
  "compile_warning": "DDL accepted by server. NZPLSQL body compilation is deferred to the first CALL — a syntax error will only surface then. Pass validate_compile=true to force a check now.",
  "compile_error": "plpgsql: ERROR during compile of PROC_NAME near line 1",
  "compiled": false
}
```

**Reglas**:
- Guarda de entorno (`assert_env_safe`): si la BD del perfil activo **no** empieza con `PROD_`, cualquier identificador `PROD_*` en el SQL → `GUARD_REJECTED` código `PROD_REF_IN_NONPROD`. Evita compilar en desarrollo código que apunta a producción. Es un escaneo conservador (un literal con `PROD_` también dispara; falla cerrado).
- `allow_prod_reads=true` desactiva **únicamente** esa guarda: compilar un `CREATE` es inerte (las escrituras reales solo ocurren en `CALL`), así que el flag relaja el escaneo textual de compilación, no el comportamiento en ejecución. El default `false` conserva el bloqueo (falla cerrado). No se intenta distinguir lecturas de escrituras: el flag es la certificación explícita del caller.
- `echo_sql` controla **solo** la ejecución real: con `false`, `sql_to_execute` queda `null` y la respuesta se reduce a metadatos (`executed`, `duration_ms`), para compilar en lote sin arrastrar el DDL completo al contexto. En `dry_run` el SQL se devuelve **siempre**, porque el preview es el objetivo de ese modo.
- **Compilación perezosa NZPLSQL**: Netezza acepta el DDL aunque el cuerpo sea inválido — compila en el primer `CALL`. Por eso `executed=true` **no implica que el SP sea válido**. Para `statement_type="procedure"`, la respuesta siempre lleva `compile_warning` explicando esto.
- `validate_compile=true`: fuerza la compilación ejecutando `CALL schema.proc()` sin argumentos. Si el SP acepta 0 argumentos y el cuerpo es válido, el SP **se ejecuta** de verdad (efecto secundario). El caller acepta este riesgo al pasar el flag.
- Todo el SQL pasa por `sql_guard.validate(mode="admin")`; se exige `CREATE`.
- Ejecuta contra la BD del perfil activo (no acepta `database` cross-DB).
- No usar para tablas (`nz_create_table`) ni para ejecutar un procedimiento (`nz_call_procedure`).

---

#### 33. `nz_call_procedure`

Ejecuta un procedimiento almacenado vía `CALL schema.proc(args)` y devuelve el return code + los mensajes `NOTICE`/`RAISE` que emite el SP (modo `admin`). Aplica a on-prem y a la nube `nzsaas`. Ver `docs/adr/0015-sql-guard-call-statement.md`.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | Debe coincidir con la BD del perfil activo. |
| `schema` | string (required) | |
| `procedure` | string (required) | |
| `args` | array de escalares (optional) | `str`/`int`/`float`/`bool`/`null`. Se pasan **parametrizados** (`?`), nunca concatenados. Máx 100. |
| `signature` | string (optional) | Firma de tipos `(TIPO, …)` del overload; si se da, se valida que el nº de args coincida. |
| `dry_run` | bool (default **true**) | Si `true`, devuelve `call_sql` sin ejecutar. |
| `confirm` | bool (**required if** `dry_run=false`) | |
| `timeout_s` | int (optional, 1..300) | Sin valor: bloquea sin límite hasta que el SP devuelve (adecuado para procedimientos de 10–20 min). Con valor: aplica `min(timeout_s, 300)` al socket. |

**Output**:
```json
{
  "dry_run": false,
  "call_sql": "CALL DBO.NZMCP_SMOKE_CALL(?)",
  "executed": true,
  "return_value": 50,
  "messages": ["nz-mcp: recibido 5", "nz-mcp: paso 2 ok"],
  "duration_ms": 110
}
```

**Reglas**:
- `sql_guard` clasifica `CALL` (kind `CALL`) y lo permite **solo en `admin`** (rechazo `STATEMENT_NOT_ALLOWED` en read/write). Ruta dedicada de regex que **solo acepta placeholders `?`**: un argumento literal se rechaza (`UNKNOWN_STATEMENT`), forzando parametrización.
- Guarda de entorno `assert_env_safe`: un `CALL` a un SP `PROD_*` desde un perfil no productivo → `PROD_REF_IN_NONPROD`.
- `return_value` es el valor devuelto por el SP con su **tipo nativo** (un `INT` sale como número `50`, no como `"50"`; `null` si no hay result set), para que `return_value == 0` no exija parseo en el cliente (issue #310). Un `NUMERIC`/`DECIMAL` se normaliza a `int` si es entero o a `float` si no; un tipo que JSON no puede llevar (`DATE`/`TIMESTAMP`, `bytes`) se serializa a string. `messages` son los `NOTICE`/`RAISE` capturados de `cursor.notices`.
- Si el SP falla tras emitir NOTICEs, los mensajes previos al fallo se devuelven en `error.context["partial_notices"]` (el campo `messages` del output feliz sigue siendo la lista completa).
- Un timeout de socket lanza `QueryTimeoutError` (código `QUERY_TIMEOUT`) con `context["orphan_session_risk"]=true` y `context["partial_notices"]`; el servidor puede seguir ejecutando el SP (nzpy no expone `cancel()`).
- No usar para crear un SP (`nz_execute_ddl`) ni para leer su DDL (`nz_get_procedure_ddl`).

---

#### 34. `nz_drop_procedure`

Elimina un overload de procedimiento vía `DROP PROCEDURE schema.proc(tipos)` (modo `admin`, `confirm` obligatorio). Netezza desambigua overloads por la **firma de tipos de argumentos**, que es obligatoria. Aplica a on-prem y a la nube `nzsaas`.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | Debe coincidir con la BD del perfil activo. |
| `schema` | string (required) | |
| `procedure` | string (required) | |
| `signature` | string (required) | Lista de **tipos** de argumentos del overload, p. ej. `(DATE, VARCHAR(20))` o `INT4`. Se valida token a token (patrón de tipo) antes de interpolarse; todo el statement pasa por `sql_guard`. |
| `confirm` | bool (**required**, debe ser `true`) | Sin `dry_run`, igual que `nz_drop_table`. |
| `if_exists` | bool (default `true`) | Si `true` y el procedimiento no existe, es un no-op (`dropped=false`). NPS no parsea `IF EXISTS` en `DROP PROCEDURE`, así que se resuelve en la capa Python (chequeo de catálogo). |

**Output**: `{ "dropped": true, "duration_ms": 12 }` — `dropped=false` cuando `if_exists=true` y no existía.

**Reglas**:
- `sql_guard.validate(mode="admin")` clasifica el statement como `DROP`.
- Guarda de entorno `assert_env_safe`: eliminar un overload `PROD_*` desde un perfil no productivo → `GUARD_REJECTED` código `PROD_REF_IN_NONPROD`, incluso con `if_exists=true` (dispara antes del chequeo de catálogo) (issue #278).
- No usar para tablas (`nz_drop_table`) ni para crear/ejecutar procedimientos (`nz_execute_ddl` / `nz_call_procedure`).

---

#### 35. `nz_switch_database`

Cambia la **base de datos de trabajo del perfil activo** reutilizando sus credenciales, para que las tools siguientes resuelvan nombres sin calificar contra ella (p. ej. moverse a `DESA_MAESTROBI` y consultar `DBO.EFE_MC_CREDITOS` sin prefijo de BD). Pensado para un mismo servidor/usuario con muchas BDs, sin pre-crear un perfil por BD. Ver `docs/adr/0016-tool-switch-database.md`.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | Nombre de la BD destino. Se valida (`[A-Z][A-Z0-9_]*`) y debe ser **visible** en `_v_database` para el usuario del perfil. |

**Output**: `{ "switched_to": "DESA_MAESTROBI", "previous_database": "DESA_MODELOS", "profile": "nzsaas", "mode": "admin" }`

**Reglas**:
- Actualiza el campo `database` del perfil activo en `profiles.toml` (persiste, como `nz_switch_profile` con `active`). El output da `previous_database` para poder volver.
- **No** cambia `host`/`user`/`mode` (para eso está `nz_switch_profile`); cambiar de BD es benigno (ya se puede leer cualquier BD con `BD..objeto`).
- BD no visible → `OBJECT_NOT_FOUND` con la lista disponible. Cambiar a la misma BD es un no-op (no consulta el catálogo).

---

#### 36. `nz_alter_table`

Aplica `ALTER TABLE` **aditivos** sobre una tabla existente (modo `admin`): `ADD COLUMN`, `SET DEFAULT`, `DROP DEFAULT` y `RENAME COLUMN`. Recibe la operación como **input estructurado** (no SQL crudo) y construye cada sentencia con identificadores y tipos validados. Pensado para el arranque de un pase de REN/batch (`ALTER TABLE ... ADD COLUMN`), que Netezza no permite dentro de un SP y que `nz_execute_ddl` no cubre (solo compila procedure/view). Ver `docs/adr/0034-tool-alter-table.md`.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | Debe coincidir con la BD del perfil activo. |
| `schema` | string (required) | |
| `table` | string (required) | Tabla existente a modificar. |
| `add_columns` | array (optional) | `{name, type, nullable, default}`; mismo esquema que `nz_create_table`. Cada entrada se emite como `ADD COLUMN`. |
| `set_defaults` | array (optional) | `{column, default}`; se emite `ALTER COLUMN <col> SET DEFAULT <valor>`. |
| `drop_defaults` | array of string (optional) | Nombres de columna; se emite `ALTER COLUMN <col> DROP DEFAULT`. |
| `rename_columns` | array (optional) | `{from, to}`; se emite `RENAME COLUMN <from> TO <to>`. |
| `dry_run` | bool (default **true**) | Si `true`, devuelve `statements_to_execute` sin ejecutar y sin abrir conexión. |
| `confirm` | bool (**required if** `dry_run=false`) | Debe ser `true` para ejecutar cuando `dry_run=false`. |

Al menos una de las cuatro listas de operaciones debe venir no vacía; si no → `INVALID_INPUT`. El orden canónico de las sentencias es `ADD COLUMN` → `SET DEFAULT` → `DROP DEFAULT` → `RENAME COLUMN`.

**Output** (dry-run `true`):
```json
{
  "dry_run": true,
  "statements_to_execute": [
    "ALTER TABLE DBO.CLIENTES ADD COLUMN SEGMENTO CHARACTER VARYING(20)",
    "ALTER TABLE DBO.CLIENTES ALTER COLUMN SALDO SET DEFAULT 0"
  ],
  "executed": false,
  "statements_executed": 0,
  "duration_ms": 0
}
```

**Output** (ejecución real):
```json
{
  "dry_run": false,
  "statements_to_execute": null,
  "executed": true,
  "statements_executed": 2,
  "duration_ms": 37
}
```

**Reglas**:
- **Input estructurado**: el caller declara la operación como datos; la tool construye el SQL con el validador de identificadores de catálogo y el validador de fragmentos de tipo. No se acepta SQL crudo.
- **Solo acciones aditivas/seguras**: `ADD COLUMN`, `SET DEFAULT`, `DROP DEFAULT`, `RENAME COLUMN`. `DROP COLUMN` y `ALTER VIEW` se **rechazan**; cualquier otra acción no listada también (default-deny).
- Todo el SQL pasa por `sql_guard.validate(mode="admin")`, que exige kind `ALTER`, target `TABLE` y una acción de la allowlist; una violación devuelve `GUARD_REJECTED` con código **`ALTER_ACTION_NOT_ALLOWED`**.
- Guarda de entorno `assert_env_safe`: si la BD del perfil activo **no** empieza con `PROD_`, cualquier identificador `PROD_*` en el SQL → `GUARD_REJECTED` código `PROD_REF_IN_NONPROD`.
- **Multi-sentencia en una sola conexión**: las N sentencias se ejecutan secuencialmente en la misma conexión. Netezza auto-commitea DDL, así que si una falla, **las anteriores ya quedaron aplicadas**; la respuesta no expone aplicación parcial (no hay `statements_applied`). El caller debe verificar el catálogo si importa.
- **Solo metadatos en ejecución**: `statements_to_execute` vuelve `null`; el DDL solo se devuelve como preview en `dry_run`.
- No usar para `CREATE` (`nz_create_table`) ni para `DROP` (`nz_drop_table`).

---

#### 37. `nz_drop_view`

Elimina una vista vía `DROP VIEW schema.view` (modo `admin`, `confirm` obligatorio). Cierra el hueco de que `nz_execute_ddl` compila vistas pero ninguna tool las borra, lo que bloqueaba limpiar objetos de prueba (issue #273).

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | Debe coincidir con la BD del perfil activo. |
| `schema` | string (required) | |
| `view` | string (required) | |
| `confirm` | bool (**required**, debe ser `true`) | Sin `dry_run`, igual que `nz_drop_table`. |
| `if_exists` | bool (default `true`) | Si `true` y la vista no existe, es un no-op (`dropped=false`). NPS no parsea `IF EXISTS` en `DROP VIEW` en ninguna forma (ni prefijo ni sufijo, a diferencia de `DROP TABLE`) — verificado en vivo contra NPS 11.2.1.11-IF1 — así que se resuelve en la capa Python (chequeo de catálogo, igual que `nz_drop_procedure`). |

**Output**: `{ "dropped": true, "duration_ms": 8 }` — `dropped=false` cuando `if_exists=true` y no existía.

**Reglas**:
- `sql_guard.validate(mode="admin")` clasifica el statement como `DROP`.
- Guarda de entorno `assert_env_safe`: eliminar una vista `PROD_*` desde un perfil no productivo → `GUARD_REJECTED` código `PROD_REF_IN_NONPROD`, incluso con `if_exists=true` (dispara antes del chequeo de catálogo) (issue #278).
- No usar para tablas (`nz_drop_table`) ni para procedimientos (`nz_drop_procedure`).

---

---

#### 38. `nz_call_procedure_async`

Lanza un SP vía `CALL schema.proc(args)` en un **hilo daemon** y devuelve un `job_id` inmediatamente sin bloquear el event loop. Pensado para SPs de larga ejecución (> 30 s) donde `nz_call_procedure` bloquearía todas las llamadas MCP durante la espera. Requiere modo `admin` y `confirm=true`. Ver `docs/adr/0036-nz-call-procedure-asincrono.md`.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | Debe coincidir con la BD del perfil activo. |
| `schema` | string (required) | |
| `procedure` | string (required) | |
| `args` | array de escalares (optional) | `str`/`int`/`float`/`bool`/`null`. Se pasan parametrizados, nunca concatenados. Máx 100. |
| `signature` | string (optional) | Firma de tipos `(TIPO, …)` del overload; si se da, valida que el nº de args coincida. |
| `confirm` | bool (**required**, debe ser `true`) | |

**Output**:
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "running",
  "session_id": null,
  "poll_after_s": 2,
  "hint_es": "Sondea con nz_job_poll(job_id='...') en unos 2 s; el intervalo sugerido crece mientras el job siga corriendo.",
  "hint_en": "Poll with nz_job_poll(job_id='...') in about 2 s; the suggested interval grows while the job keeps running."
}
```

**Reglas**:
- Máx **5 jobs simultáneos** en memoria; superar el límite → `JOB_LIMIT_REACHED`.
- Captura `SELECT CURRENT_SID` inmediatamente al abrir la conexión (escalar Netezza seguro bajo concurrencia: cada sesión devuelve siempre su propio ID); `session_id` queda expuesto en `nz_job_poll` para que un DBA lo use con `nzsession` si necesita abortar el SP manualmente. **Caveat**: bajo alta concurrencia el session_id puede coincidir con otra sesión activa si CURRENT_SID no está disponible en el perfil (en ese caso permanece `null`). `session_id` viene **siempre `null` en el lanzamiento**: el hilo en segundo plano todavía no abre la conexión cuando `nz_call_procedure_async` responde; aparece en la primera respuesta de `nz_job_poll`.
- `poll_after_s` sugiere el próximo intervalo de sondeo en segundos, **no un fijo de 30 s**: arranca bajo (2 s) para no penalizar SPs cortos y crece con el tiempo transcurrido, con tope de 30 s para SPs largos. `nz_job_poll` devuelve el mismo campo recalculado en cada sondeo mientras el job siga `running`/`cancelling`.
- Mismo conjunto de guardas que `nz_call_procedure`: `sql_guard` (kind `CALL`), `assert_env_safe` (`PROD_REF_IN_NONPROD`), solo placeholders `?`.
- Los jobs expiran y se borran del store **1 hora** después de completar (estado `done`/`failed`/`cancelled`).
- No usar para SPs cortos (< 30 s): `nz_call_procedure` es más simple y devuelve el resultado en el mismo llamado.

---

#### 39. `nz_job_poll`

Devuelve el estado actual de un job lanzado por `nz_call_procedure_async`. Modo `read`. No tiene efecto secundario.

| Input | Tipo | Descripción |
|---|---|---|
| `job_id` | string (required) | UUID devuelto por `nz_call_procedure_async`. |

**Output** (en ejecución):
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "running",
  "session_id": 12345,
  "elapsed_ms": 45200,
  "poll_after_s": 30,
  "partial_notices": [],
  "return_value": null,
  "messages": [],
  "duration_ms": null,
  "error": null
}
```

**Output** (completado):
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "done",
  "session_id": 12345,
  "elapsed_ms": 185400,
  "poll_after_s": null,
  "partial_notices": ["NOTICE: paso 1 ok", "NOTICE: paso 2 ok"],
  "return_value": 1,
  "messages": ["NOTICE: paso 1 ok", "NOTICE: paso 2 ok"],
  "duration_ms": 185100,
  "error": null
}
```

**Reglas**:
- Job no encontrado (expirado o ID incorrecto) → `JOB_NOT_FOUND`.
- **Dos duraciones, no confundirlas**: `elapsed_ms` es tiempo de reloj desde que se llamó a `nz_call_procedure_async` (incluye abrir la conexión, sigue creciendo en cada sondeo); `duration_ms` es lo que tardó el `CALL` dentro de Netezza y solo se rellena cuando `status == "done"` — es el número que responde "¿cuánto tardó el SP?".
- `poll_after_s` sugiere el próximo intervalo de sondeo en segundos, adaptado al tiempo transcurrido (crece hasta un tope de 30 s); es `null` cuando el job ya terminó (`done`/`failed`/`cancelled`) porque no hace falta volver a sondear.
- `partial_notices` puede llegar vacío mientras el SP corre: nzpy entrega los `NOTICE` junto con el resultset al terminar, no de forma incremental. `messages` solo está completo cuando `status == "done"`.
- `return_value` usa el **tipo nativo** del SP, igual que `nz_call_procedure` (un `INT` sale como número, `null` si no hay result set) — ver § 33 (issue #310).
- `error` tiene forma `{code, detail, partial_notices}` cuando `status == "failed"`.
- **El job store es en memoria**: si el servidor MCP reinicia, todos los jobs desaparecen. Guarda el `job_id` en otra parte si el SP es crítico.

---

#### 40. `nz_find_column`

Busca columnas por patrón de nombre entre **tablas y vistas** de una base de datos (excluye vistas de sistema/gestión, tablas externas y secuencias). Modo `read`. Responde "¿dónde vive este dato?" sin tener que adivinar los nombres de columna de `_V_RELATION_COLUMN` (`NAME`/`ATTNAME`, no `TABLENAME`/`COLUMNNAME`).

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | BD a inspeccionar (identificador validado para interpolación `<BD>..`). |
| `column_pattern` | string (required) | Filtro `LIKE` sobre el nombre de columna. Match case-insensitive. |
| `schema_pattern` | string (optional) | Filtro `LIKE` sobre el esquema. Match case-insensitive. |
| `table_pattern` | string (optional) | Filtro `LIKE` sobre la tabla/vista. Match case-insensitive. |
| `max_rows` | int (default: perfil, cap `MAX_ROWS_CAP`) | Tope de coincidencias devueltas. |

**Output**:
```json
{
  "columns": [
    {"schema": "DBO", "table": "EFE_MC_CREDITOS", "column": "NUMDOCUMENTO", "type": "CHARACTER VARYING(12)"}
  ],
  "truncated": false,
  "hint": null,
  "duration_ms": 58
}
```

**Reglas**:
- Sin coincidencias → `columns: []`, no es un error (mismo criterio que `nz_list_tables` / `nz_list_procedures`).
- `truncated` + `hint` cuando hay más coincidencias que `max_rows` (mismo patrón que `nz_list_procedures`, ADR 0018).
- Fuera de alcance: búsqueda por tipo de dato o por valor de columna.

---

#### 41. `nz_profile_column`

Perfila una columna en una sola pasada de solo lectura: total de filas, nulos, % de nulos, distintos, mínimo/máximo y los `top_n` valores más frecuentes. Es el paso previo al análisis de una tabla nueva, que hasta ahora exigía escribir los agregados a mano para cada columna.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | Debe coincidir con la BD del perfil activo (los `SELECT` de datos corren en la sesión; misma regla que `nz_table_sample`). |
| `schema` | string (required) | |
| `table` | string (required) | |
| `column` | string (required) | Columna a perfilar. |
| `top_n` | int (default 10, cap 50) | Nº de valores más frecuentes a devolver. |

**Output**:
```json
{
  "total": 37466,
  "nulls": 0,
  "null_pct": 0.0,
  "distinct": 33677,
  "min": "2026-04-01",
  "max": "2026-06-30",
  "top_values": [{"value": "PENDIENTE", "count": 123}],
  "hint": null,
  "duration_ms": 820
}
```

**Reglas**:
- Ejecuta dos queries `SELECT` validadas por `sql_guard` (`mode: read`): una de agregados (`COUNT`/`SUM CASE`/`COUNT DISTINCT`/`MIN`/`MAX`) y una de `GROUP BY` + `ORDER BY count DESC` + `LIMIT top_n` para los valores más frecuentes.
- Los `NULL` no entran en `top_values` (se reportan aparte en `nulls`).
- `min`/`max` se serializan como texto (`YYYY-MM-DD`, `YYYY-MM-DD HH:MM:SS`, etc.).
- Verifica la existencia de tabla y columna contra `_v_relation_column` antes de perfilar: tabla ausente o columna ausente → `OBJECT_NOT_FOUND` (con la lista de columnas visibles en el contexto de la columna ausente).
- `hint` se rellena cuando hay más valores distintos que `top_n` (sugiere subir `top_n`).
- `distinct` y `min`/`max` recorren la columna completa; en tablas muy grandes puede ser costoso. No usar para percentiles ni detección de outliers (fuera de alcance de este issue).

---

#### 42. `nz_list_constraints`

Lista constraints `PRIMARY KEY`/`FOREIGN KEY`/`UNIQUE` de un esquema completo, o de una sola tabla si se da `table`. Modo `read`. Consulta `_V_RELATION_KEYDATA` (`CONTYPE IN ('p', 'f', 'u')`), agrupando filas por constraint con las columnas en el orden de la clave (`CONSEQ`).

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | BD a inspeccionar (identificador validado para interpolación `<BD>..`). |
| `schema` | string (required) | Esquema a inspeccionar. |
| `table` | string (optional) | Nombre exacto de tabla (no admite `LIKE`). Si se omite, todas las tablas del esquema. |
| `max_rows` | int (default: perfil, cap `MAX_ROWS_CAP`) | Tope de constraints devueltos. |

**Output**:
```json
{
  "constraints": [
    {"table": "EFE_MC_CREDITOS", "name": "PK_EFE_MC_CREDITOS", "type": "p", "columns": ["CODCREDITO"]}
  ],
  "truncated": false,
  "hint": null,
  "duration_ms": 42
}
```

**Reglas**:
- `type` es el código crudo del catálogo: `p` (primary key), `f` (foreign key), `u` (unique). No se traduce.
- Sin `table`: sin constraints en el esquema → `constraints: []`, no es un error.
- Con `table`: si la tabla **no existe** (no resuelve contra `_V_TABLE`) → `OBJECT_NOT_FOUND`. Si existe pero no tiene constraints → `constraints: []` (distingue "no existe" de "no tiene claves", el motivo original del issue #306).
- `truncated` + `hint` cuando hay más constraints que `max_rows` (mismo patrón que `nz_list_procedures` / `nz_find_column`, ADR 0018).
- Fuera de alcance: validación de integridad de datos (solo metadatos); referencias de FK (tabla/columnas referenciadas) — para eso, `nz_describe_table`.

---

#### 43. `nz_describe_view`

Describe las columnas/tipos de una vista y las relaciones que lee (`depends_on`), en modo `read`. Reutiliza `nz_describe_table` para las columnas y el `kind` (una vista se resuelve como `VIEW`, sin `distribution`), y deriva `depends_on` **parseando el `DEFINITION` de `_V_VIEW` con sqlglot** (solo lectura del árbol, nunca se re-serializa) y resolviendo el `kind` real de cada referencia contra el catálogo (`_V_TABLE` / `_V_VIEW`). Se añadió porque `nz_find_table_references` solo cubre SPs: hasta ahora "¿qué alimenta esta vista?" era abrir DDLs y parsear a ojo (issue #304).

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | BD a inspeccionar (identificador validado para interpolación `<BD>..`). |
| `schema` | string (required) | Esquema de la vista. |
| `view` | string (required) | Nombre de la vista. |

**Output**:
```json
{
  "name": "V_CASCADAS",
  "kind": "VIEW",
  "columns": [
    {"name": "FECCORTE", "type": "DATE", "nullable": true, "default": null}
  ],
  "depends_on": [
    {"database": "DESA_MODELOS", "schema": "DBO", "name": "V_CASCADASUNIVERSO", "kind": "VIEW"},
    {"database": "PROD_MODELOS", "schema": "DBO", "name": "T_REMOTE", "kind": "TABLE"}
  ],
  "duration_ms": 210
}
```

**Reglas**:
- Si el objeto no existe o no es visible → `OBJECT_NOT_FOUND`. Si existe pero **no es una vista** → `OBJECT_NOT_FOUND` con `object_type` del tipo real (`TABLE` / `EXTERNAL TABLE`); para tablas usar `nz_describe_table`.
- `depends_on` es **best-effort**: si el `DEFINITION` no parsea con sqlglot se devuelve `[]` (no es un error); `kind` es `UNKNOWN` cuando la referencia no resuelve contra el catálogo.
- **Cross-database**: una referencia cualificada con otra BD (`OTRA_BD.ESQ.TABLA`) se resuelve contra **esa** BD y se reporta con su `database`, para que un homónimo local no enmascare la dependencia real. Sin cualificar, se asume la BD/esquema de la vista.
- Fuera de alcance: lineage a nivel de columna; recorrido recursivo (para eso, `nz_object_dependencies`).

---

#### 44. `nz_object_dependencies`

Recorre dependencias de objeto (vistas/tablas) en modo `read`, en una dirección: `up` (qué lee el objeto) o `down` (qué lee al objeto), hasta `depth` niveles. `up` sigue el `DEFINITION` parseado de cada vista; `down` **no tiene catálogo** (Netezza no registra dependencias de vistas en `_V_DEPEND`, solo funciones/librerías), así que escanea los `DEFINITION` de las vistas del esquema dado y conserva las que referencian el nodo. El recorrido es BFS, deduplicado por `(schema, name)`, con tope de profundidad (5) y de nodos (200). Cierra el caso "¿puedo cambiar esta tabla sin romper el reporte?" (issue #304).

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | BD a inspeccionar (identificador validado para interpolación `<BD>..`). |
| `schema` | string (required) | Esquema del objeto y universo del escaneo `down`. |
| `object` | string (required) | Nombre del objeto (tabla o vista). |
| `direction` | `"up"` \| `"down"` (default: `"up"`) | `up` = de qué depende; `down` = qué depende de él. |
| `depth` | int (1..5, default: 1) | Niveles máximos a recorrer. |

**Output**:
```json
{
  "name": "V_CASCADAS",
  "kind": "VIEW",
  "direction": "up",
  "depth": 2,
  "nodes": [
    {"database": "DESA_MODELOS", "schema": "DBO", "name": "V_CASCADASUNIVERSO", "kind": "VIEW", "level": 1},
    {"database": "PROD_MODELOS", "schema": "DBO", "name": "T_REMOTE", "kind": "TABLE", "level": 1}
  ],
  "truncated": false,
  "duration_ms": 340
}
```

**Reglas**:
- Si el objeto raíz no existe o no es visible → `OBJECT_NOT_FOUND`.
- **Cross-database**: los nodos llevan su `database`; una referencia a otra BD se resuelve contra esa BD y no se colapsa con un homónimo local. La deduplicación del BFS usa `(database, schema, name)`, no `(schema, name)`.
- `down` está acotado al esquema dado (no busca referencias en otros esquemas) y es más costoso: escanea y parsea el `DEFINITION` de cada vista del esquema.
- `truncated=true` cuando se alcanza el tope de 200 nodos antes de agotar `depth`.
- Fuera de alcance: lineage a nivel de columna; referencias dentro de SPs (para eso, `nz_find_table_references`).

---

#### 45. `nz_compare_tables`

Compara el esquema de dos tablas o vistas: columnas solo en A, solo en B, discrepancias de tipo/nullability y discrepancias de posición ordinal. Modo `read`. Útil antes de migraciones, conciliaciones de datos o validación entre capas (ej. staging vs final).

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | BD de la tabla A (y default para tabla B si `database_b` no se especifica). |
| `schema_a` | string (required) | Esquema de la tabla A. |
| `table_a` | string (required) | Nombre de la tabla/vista A. |
| `database_b` | string (optional) | BD de la tabla B (default: `database`). |
| `schema_b` | string (optional) | Esquema de la tabla B (default: `schema_a`). |
| `table_b` | string (required) | Nombre de la tabla/vista B. |

**Output**:
```json
{
  "identical": false,
  "columns_in_a": 33,
  "columns_in_b": 19,
  "columns_in_common": 4,
  "only_in_a": [
    {"column": "FECCORTE", "type": "CHARACTER VARYING(10)", "nullable": true, "position": 1}
  ],
  "only_in_b": [
    {"column": "FECHACORTE", "type": "CHARACTER VARYING(10)", "nullable": true, "position": 1}
  ],
  "type_mismatches": [
    {
      "column": "NUMDOCUMENTO",
      "type_a": "CHARACTER VARYING(12)",
      "type_b": "CHARACTER VARYING(4000)",
      "nullable_a": true,
      "nullable_b": false
    }
  ],
  "position_mismatches": [
    {"column": "CODCREDITO", "position_a": 1, "position_b": 4}
  ],
  "duration_ms": 74
}
```

**Reglas**:
- `identical` es `true` cuando ambos esquemas coinciden exactamente en columnas, tipos, nullability y posiciones.
- La comparación de nombres de columna es case-insensitive (mayúsculas de catálogo).
- Si `table_a` o `table_b` no existe, falla con `ObjectNotFoundError` (`code: OBJECT_NOT_FOUND`).
- No compara datos entre tablas (fuera de alcance de esta tool).

---

#### 46. `nz_maintenance`

Ejecuta DDL de **mantenimiento** sobre una tabla existente (modo `admin`): refresco de estadísticas (`generate_statistics`) y recuperación de espacio (`groom`, `vacuum`). Recibe la operación como **input estructurado** (acción de una allowlist cerrada + identificadores validados), nunca SQL crudo. Cubre el hueco de que `nz_execute_ddl` solo compila `procedure|view` y `nz_alter_table` es aditivo: hasta ahora `GENERATE STATISTICS` / `GROOM TABLE` obligaban a salir a `nzsql` tras una carga por ETL. Cierra issue #307.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | Debe coincidir con la BD del perfil activo. |
| `schema` | string (required) | |
| `table` | string (required) | Tabla existente a mantener. |
| `action` | `"generate_statistics"` \| `"groom"` \| `"vacuum"` (required) | Allowlist cerrada; cualquier otro valor → `INVALID_MAINTENANCE_ACTION`. |
| `dry_run` | bool (default **true**) | Si `true`, devuelve `statements_to_execute` sin ejecutar y sin abrir conexión. |
| `confirm` | bool (**required if** `dry_run=false`) | Debe ser `true` para ejecutar cuando `dry_run=false`. |
| `echo_sql` | bool (default **true**) | Solo afecta a la ejecución real: con `false`, `statements_to_execute` vuelve `null` (el `dry_run` siempre devuelve el SQL, que es su razón de ser), mismo criterio que `nz_execute_ddl`. |

**Output** (dry-run `true`):
```json
{
  "action": "groom",
  "dry_run": true,
  "statements_to_execute": ["GROOM TABLE DBO.CLIENTES"],
  "executed": false,
  "statements_executed": 0,
  "duration_ms": 0
}
```

**Output** (ejecución real):
```json
{
  "action": "generate_statistics",
  "dry_run": false,
  "statements_to_execute": ["GENERATE STATISTICS ON DBO.CLIENTES"],
  "executed": true,
  "statements_executed": 1,
  "duration_ms": 412
}
```

**Reglas**:
- **Input estructurado**: el caller declara la acción como dato; la tool construye la única sentencia con el validador de identificadores de catálogo. No se acepta SQL crudo.
- **Allowlist cerrada (default-deny)**: solo las tres acciones de arriba. Todo el SQL pasa por `sql_guard.validate(mode="admin")`, que clasifica un nuevo kind `MAINTENANCE` mediante un patrón dedicado (como `CALL` y el `DROP TABLE ... IF EXISTS` de Netezza): acepta **exactamente** `GENERATE STATISTICS ON schema.table`, `GROOM TABLE schema.table` y `VACUUM schema.table`, con identificadores validados y sin apilado; cualquier otra forma cae a `UNKNOWN_STATEMENT`.
- **Sintaxis `VACUUM` de NPS**: va directo sobre la tabla (`VACUUM schema.table`), **sin** `TABLE` ni `FULL` (a diferencia de Postgres). `VACUUM TABLE ...` y `VACUUM FULL ...` son error de parseo en NPS 11.2.1.11-IF1 (verificado en vivo). Además `VACUUM` exige privilegios elevados en el servidor: con una cuenta de servicio puede devolver `VACUUM: permission denied`, que se propaga como `NETEZZA_ERROR` (es un grant del usuario, no un fallo de la tool).
- Guarda de entorno `assert_env_safe`: si la BD del perfil activo **no** empieza con `PROD_`, cualquier identificador `PROD_*` en el SQL → `GUARD_REJECTED` código `PROD_REF_IN_NONPROD`.
- **Una sentencia, una conexión**: se ejecuta la única sentencia y se cierra la conexión (sin sesiones huérfanas).
- **Solo metadatos en ejecución**: con `echo_sql=false`, el SQL no se devuelve tras ejecutar.
- No usar para cambios de estructura (`nz_alter_table`), ni para crear/compilar objetos (`nz_execute_ddl`), ni para SQL crudo (`nz_query_select`).

---

#### 47. `nz_table_stats_batch`

Estadísticas de almacenamiento de **todas** las tablas de un esquema en una sola llamada, ordenadas por tamaño o por filas, desde `_V_TABLE` + `_V_TABLE_STORAGE_STAT` (las mismas vistas que `nz_table_stats`). Pensada para capacity planning: evita N llamadas de `nz_table_stats` cuando el esquema tiene cientos de objetos.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | |
| `schema` | string (required) | |
| `order_by` | `"size"` \| `"rows"` (default: `"size"`) | Métrica de orden descendente. |
| `top_n` | int (1..1000, default: 20) | Cuántas tablas devolver; cap `MAX_ROWS_CAP`. |

**Output**:
```json
{
  "tables": [
    {
      "name": "UMD_FED_DETALLEBASEMASIVAS",
      "row_count": 633792555,
      "size_bytes_used": 19403767808,
      "size_used_human": "18.1 GiB",
      "size_bytes_allocated": 19613614080,
      "size_allocated_human": "18.3 GiB",
      "skew": 4.154311,
      "skew_class": "severe",
      "table_created": "1789541807"
    }
  ],
  "order_by": "size",
  "truncated": true,
  "hint": "Mostrando las 20 tablas mayores de 733 en el esquema. Sube 'top_n' (máx 1000) para incluir más.",
  "duration_ms": 9155
}
```

**Reglas**:
- Orden descendente por `order_by`, con desempate por nombre ascendente (determinista). El ranking y el corte `top_n` se hacen en Python sobre las filas del esquema; la SQL solo filtra por esquema y ordena por nombre, así que `top_n` nunca es SQL dinámico.
- `truncated=true` cuando el esquema tiene más tablas que `top_n`; `hint` explica cómo subir `top_n` (cap `MAX_ROWS_CAP`).
- Cubre tablas base **y externas** (toda fila de `_V_TABLE` con fila en `_V_TABLE_STORAGE_STAT`); no incluye vistas. Verificado en vivo: `DESA_MODELOS.DBO` → 733 tablas (501 `TABLE` + 232 `EXTERNAL TABLE`).
- Un esquema sin tablas visibles devuelve `tables: []` (igual que `nz_list_tables`/`nz_list_views`), no `OBJECT_NOT_FOUND`: con una sola consulta al catálogo Netezza no distingue "esquema inexistente" de "esquema vacío". Los fallos del driver (incluido permiso denegado) llegan como error tipado `NETEZZA_ERROR`.
- `stats_last_analyzed` no se incluye: en NPS 11.x es siempre `null` (ver `nz_table_stats`) y repetirlo en cada fila solo añade ruido.
- `table_created` se expone tal cual lo entrega el driver (vía nzpy en NPS 11.2 es epoch en segundos, p. ej. `"1789541807"`), igual que `nz_table_stats`.
- Reutiliza `_V_TABLE` + `_V_TABLE_STORAGE_STAT`; no expone `COMMAND` de `_V_SESSION`.
- Fuera de alcance: alertas automáticas de espacio; paginación por cursor.

---

#### 48. `nz_find_duplicates`

Cuenta grupos de clave duplicados en una tabla y muestrea las claves ofensoras (modo `read`). Netezza no enforcea PK/UNIQUE (issue #134), así que el catálogo no avisa: esta tool es el control del analista para una carga que corrió dos veces o un join que multiplicó filas. Ejecuta dos `SELECT` validados por `sql_guard`: uno de conteo (`COUNT(*)` de grupos con `HAVING COUNT(*) > 1` y suma de filas) y uno de muestra (`GROUP BY ... HAVING COUNT(*) > 1 ORDER BY CNT DESC LIMIT limit`). Exige que la BD coincida con la del perfil activo (misma regla que `nz_table_sample`).

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | Debe coincidir con la BD del perfil activo. |
| `schema` | string (required) | |
| `table` | string (required) | |
| `key_columns` | array of string (required) | Columnas que forman la clave lógica (≥ 1). |
| `limit` | int (default 10, cap 100) | Máx. de grupos duplicados a muestrear. |

**Output**:
```json
{
  "duplicate_groups": 3,
  "duplicate_rows": 7,
  "sample": [{"key": ["12345"], "count": 3}],
  "truncated": false,
  "hint": null,
  "duration_ms": 420
}
```

**Reglas**:
- `duplicate_groups` = número de combinaciones de `key_columns` que aparecen más de una vez; `duplicate_rows` = total de filas que caen en esos grupos (suma de conteos).
- `sample` devuelve hasta `limit` grupos ordenados por conteo descendente; `truncated=true` + `hint` cuando hay más grupos que `limit`.
- Si la tabla no existe o no es visible → `OBJECT_NOT_FOUND`. Si alguna columna de `key_columns` no existe → `INVALID_INPUT` (con las columnas disponibles en el `detail`); `key_columns` vacío o con columnas repetidas → `INVALID_INPUT`.
- Los valores de `key` se serializan a texto (`null` se conserva como `null`).
- Fuera de alcance: comparar dos tablas (`nz_compare_rows`, #302), comparar filas completas, o borrar/corregir duplicados.

---

#### 49. `nz_compare_rows`

Compara los conjuntos de claves entre dos tablas usando `EXCEPT` / `INTERSECT` + `COUNT(*)`. Devuelve conteos exactos de claves solo-en-A, solo-en-B, en-ambas y claves nulas, más muestras acotadas de las diferencias. Modo `read`. No compara columnas completas, solo la clave indicada. Ver issue #302.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | BD. |
| `schema_a` | string (required) | Esquema de la tabla A. |
| `table_a` | string (required) | Tabla A. |
| `key_a` | string (required) | Columna clave en A. |
| `schema_b` | string (required) | Esquema de la tabla B. |
| `table_b` | string (required) | Tabla B. |
| `key_b` | string (required) | Columna clave en B. |
| `limit` | int (default: 10, max: 100) | Tope de muestra de filas de diferencia. Los conteos son siempre exactos. |

**Output**:
```json
{
  "only_in_a": 37466,
  "only_in_b": 0,
  "in_both": 33000,
  "null_keys_a": 0,
  "null_keys_b": 0,
  "sample_only_in_a": ["CR001", "CR002"],
  "sample_only_in_b": [],
  "truncated": true,
  "hint": "Muestras limitadas a 10 claves por lado; quedan 37456 de A y 0 de B. Sube el parámetro 'limit' (máx 100) para ver más.",
  "duration_ms": 820
}
```

**Errores**: `GuardRejectedError`, `ObjectNotFoundError`, `NetezzaError`, `PermissionDeniedError`.

**Reglas**:
- Todos los identificadores (esquema, tabla, clave) se validan como identificadores de catálogo antes de interpolarse en SQL.
- Si `table_a` o `table_b` no existe o no es visible → `OBJECT_NOT_FOUND` (se verifica contra `_V_RELATION_COLUMN` antes de construir el SQL, en vez de exponer el error crudo del driver).
- Las 7 sentencias se validan con `sql_guard` (`mode="read"`) antes de ejecutarse (defensa en profundidad).
- Las claves nulas se excluyen de los conteos de diferencias y se cuentan por separado (`null_keys_a`, `null_keys_b`).
- `truncated` es `true` cuando alguna diferencia supera la muestra devuelta; `hint` (ES/EN) indica cuántas claves quedaron fuera y cómo subir el `limit`.
- La tool no acepta SQL crudo; el caller solo declara coordenadas de objeto.
- Solo compara una clave; diferencias por columnas completas quedan fuera de alcance.

---

#### 50. `nz_summarize_partitions`

Resume las filas por valor de una columna de partición/periodo: una entrada por valor con su conteo, más la partición más reciente y la más antigua. Modo `read`. Responde a *"¿cargó bien el proceso de hoy?"* en un solo paso, sin escribir el `GROUP BY` a mano. Para comparar dos particiones concretas usar `nz_compare_rows` (#302); para el esquema de dos tablas, `nz_compare_tables`.

| Input | Tipo | Descripción |
|---|---|---|
| `database` | string (required) | BD de la tabla. Debe coincidir con la BD del perfil activo (misma regla que `nz_table_sample`: el `SELECT` corre en la BD de sesión). |
| `schema` | string (required) | Esquema de la tabla. |
| `table` | string (required) | Tabla. |
| `partition_column` | string (required) | Columna de corte (`FECCORTE`, `CODPERIODO`, ...). Identificador validado. |
| `max_rows` | int (optional, `1..1000`) | Tope de particiones devueltas (default: `max_rows_default` del perfil, cap `MAX_ROWS_CAP`). |

**Output**:
```json
{
  "partitions": [
    {"value": "2026-07-06", "rows": 34},
    {"value": "2026-06-30", "rows": 12318},
    {"value": "2026-05-30", "rows": 12249},
    {"value": "2026-04-30", "rows": 12865}
  ],
  "partition_count": 4,
  "latest": "2026-07-06",
  "earliest": "2026-04-30",
  "truncated": false,
  "hint": null,
  "duration_ms": 860
}
```

**Reglas**:
- Una query agregada: `SELECT <col>, COUNT(*) FROM <schema>.<tabla> GROUP BY <col> ORDER BY <col> DESC`. Identificadores validados (`validate_catalog_identifier`) y SQL pasado por `sql_guard` antes de llegar al driver.
- `latest` es la primera partición (orden `DESC`) y `earliest` la última; ambos `null` si la tabla no tiene filas. `partition_count` es el total exacto de valores distintos.
- Valores `NULL` se devuelven como `value: null` (un grupo `NULL` es un dato válido del análisis de cargas).
- **Tope duro**: si la columna tiene `MAX_ROWS_CAP` (1000) o más valores distintos → `INPUT_TOO_BROAD` con hint: no parece una columna de partición y no se devuelve un resumen parcial. Mismo principio que `nz_find_table_references` (#308): en análisis de cargas un parcial silencioso es peor que un fallo ruidoso.
- `truncated` + `hint` cuando hay más particiones que `max_rows` (mismo patrón que `nz_list_procedures` / `nz_find_column`, ADR 0018).
- Fuera de alcance: detectar cargas parciales o umbrales de anomalía; comparar particiones entre sí; crear o borrar particiones (solo lectura). Ver #338.

---

#### 51. `nz_find_table`

Busca **tablas y vistas por patrón de nombre** a través de las bases visibles (o de una sola si se indica `database`), devolviendo `{database, schema, name, kind}`. Resuelve el "¿dónde está el dato?" cuando hay decenas de bases con nombres casi idénticos: antes había que iterar BD × esquema a mano con `nz_list_tables`.

| Input | Tipo | Descripción |
|---|---|---|
| `table_pattern` | string (required) | Filtro `LIKE` sobre el nombre (case-insensitive). |
| `database` | string (optional) | Limita la búsqueda a una base; si se omite, recorre todas las visibles **salvo que el patrón no acote nada** (ver Reglas). |
| `schema_pattern` | string (optional) | Filtro `LIKE` sobre el esquema. Match case-insensitive. |
| `object_type` | enum: `TABLE` (default) \| `VIEW` \| `ALL` | `TABLE` = tablas base; `VIEW` = vistas; `ALL` = tablas base + tablas externas + vistas. |
| `max_rows` | int (default: perfil, cap `MAX_ROWS_CAP`) | Tope de coincidencias devueltas. |

**Output**:
```json
{
  "objects": [
    {"database": "DESA_MODELOS", "schema": "DBO", "name": "EFE_MC_CREDITOS", "kind": "TABLE"}
  ],
  "truncated": false,
  "hint": null,
  "duration_ms": 1500
}
```

**Reglas**:
- Consulta `_V_TABLE` (con `OBJTYPE` real) y `_V_VIEW` por cada base; `kind` refleja el tipo real (`TABLE`, `EXTERNAL TABLE`, `VIEW`).
- Recorre las bases en el orden de `nz_list_databases` y se detiene en cuanto encuentra una coincidencia de más que `max_rows`, así que un patrón raro no lee el catálogo entero de todas las bases.
- **Guard de coste** (issue #361): sin `database`, la búsqueda **no se ejecuta** si el patrón no acota nada (solo comodines `%`/`_`, que coinciden con todo). Devuelve `INPUT_TOO_BROAD` **sin abrir ninguna conexión** —no lista las bases ni las barre— con un hint que nombra `database` como escape o un patrón con algún carácter literal. Un patrón con carácter literal, aunque no se indique `database`, sigue recorriendo todas las visibles como siempre: medido en vivo, el entorno SaaS tiene 62 bases visibles y un tope de bases habría rechazado justo esa búsqueda.
- `database` inexistente o no visible → `OBJECT_NOT_FOUND`; nombre inválido → `INVALID_INPUT`.
- `truncated` + `hint` cuando hay más coincidencias que `max_rows` (mismo patrón que `nz_find_column`).
- Sin coincidencias → `objects: []`, no es un error.
- No busca por nombre de columna (eso es `nz_find_column`) ni devuelve columnas/estadísticas: solo la ubicación del objeto.

---

## Convenciones comunes

### Tool annotations (MCP)

Cada tool declara `annotations` para que el cliente MCP muestre diálogos adecuados:

| Tool | `readOnlyHint` | `destructiveHint` | `idempotentHint` |
|---|---|---|---|
| `nz_query_select`, `nz_explain`, `nz_list_*`, `nz_describe_*`, `nz_object_dependencies`, `nz_table_sample`, `nz_table_stats`, `nz_table_stats_batch`, `nz_summarize_partitions`, `nz_get_table_ddl`, `nz_get_view_ddl`, `nz_get_procedure_ddl`, `nz_get_procedure_section`, `nz_get_procedure_size`, `nz_get_procedure_table_logic`, `nz_get_procedures_ddl_batch`, `nz_find_table_references`, `nz_find_column`, `nz_find_table`, `nz_find_duplicates`, `nz_compare_rows`, `nz_compare_tables`, `nz_export_ddl`, `nz_current_profile`, `nz_profile_column` | true | false | true |
| `nz_insert` | false | false | false |
| `nz_insert_select` | false | false | false |
| `nz_update`, `nz_delete` | false | true | false |
| `nz_create_table` | false | false | true |
| `nz_create_table_as` | false | false | false |
| `nz_clone_procedure` | false | false | true |
| `nz_execute_ddl` | false | false | true |
| `nz_call_procedure` | false | **true** | false |
| `nz_truncate`, `nz_drop_table`, `nz_drop_procedure`, `nz_drop_view` | false | **true** | true |
| `nz_switch_profile`, `nz_switch_database` | false | false | true |
| `nz_alter_table` | false | true | false |
| `nz_maintenance` | false | false | true |
| `nz_call_procedure_async` | false | **true** | false |
| `nz_job_poll` | true | false | true |

### Formato de errores

Todas las tools devuelven errores con estructura estable:

```json
{
  "error": {
    "code": "GUARD_REJECTED",
    "message_en": "SELECT tool received a DELETE statement",
    "message_es": "La tool SELECT recibió una sentencia DELETE",
    "hint_en": "Use nz_delete instead",
    "hint_es": "Usa nz_delete en su lugar",
    "context": {}
  }
}
```

`hint_en` / `hint_es` están **siempre presentes** y valen `null` cuando ninguna regla es lo bastante específica: un campo que aparece y desaparece es más difícil de ramificar para un modelo que un `null` (ADR 0023). Un hint genérico ("revisa los argumentos") no se emite nunca. Cuando el error se construye con hints en su `context` (caso de `CONNECTION_FAILED`), el servidor los **promociona** al nivel superior y los quita del `context` para no enviarlos dos veces.

Códigos estables (contrato):
`GUARD_REJECTED`, `PERMISSION_DENIED`, `PROFILE_NOT_FOUND`, `CONNECTION_FAILED`, `QUERY_TIMEOUT`, `RESULT_TOO_LARGE`, `RESPONSE_TOO_LARGE`, `INPUT_TOO_BROAD`, `INVALID_INPUT`, `CONFIRM_REQUIRED`, `NETEZZA_ERROR`, `INTERNAL_ERROR`, `OBJECT_NOT_FOUND`, `SECTION_NOT_FOUND`, `PROCEDURE_ALREADY_EXISTS`, `OVERLOAD_AMBIGUOUS`, `CLONE_VALIDATION_FAILED`, `UNKNOWN_TOOL`.

Cuando `tools/call` pide un nombre que no está registrado, `serve` devuelve un resultado MCP con `isError: true`. Tanto el texto JSON como `structuredContent` contienen el error `UNKNOWN_TOOL`, el nombre en `context.tool` y la indicación de consultar `tools/list` en ambos idiomas. El cliente puede continuar en la misma sesión.

`INVALID_INPUT` cubre tanto las validaciones de las tools como **todo** `ValidationError` de pydantic al validar los argumentos. En el caso de pydantic el `detail` es un resumen compacto `campo: motivo` separado por `; ` (sin la URL de docs ni el valor de entrada que `str(exc)` incluye), acotado a 5 campos más `(+N more)`. Si faltan argumentos obligatorios el hint los nombra; si sobran argumentos desconocidos y no falta ninguno, nombra los que hay que quitar; en cualquier otro caso el hint es `null`.

`OBJECT_NOT_FOUND` lleva en su `context` `object_type` (`table`, `procedure`, `database`) más las coordenadas del objeto. Cuando el tipo tiene una tool de listado que responde a la pregunta y se conocen `database` y `schema`, el hint remite a ella (`nz_list_tables` / `nz_list_procedures`). `nz_switch_database` no lleva hint: ya devuelve la lista de bases visibles en su propio `detail`.

`NETEZZA_ERROR` clasifica el texto del driver contra una tabla de patrones y adjunta el hint correspondiente (catálogo i18n `NETEZZA_ERROR.HINT.<patrón>`): `MULTI_ROW_VALUES` (Netezza rechaza `VALUES (..),(..)` → usar `nz_insert` o `nz_insert_select`), `RELATION_NOT_FOUND`, `ATTRIBUTE_NOT_FOUND` y `PERMISSION_DENIED`. Un texto no visto antes no recibe hint.

`CONNECTION_FAILED` añade en su `context` un campo `cause` con la causa clasificada del fallo, y publica en `hint_es` / `hint_en` (nivel superior del error) la salida accionable para esa causa (catálogo i18n `CONNECTION_FAILED.HINT.<cause>`). Valores estables de `cause`: `AUTH_REJECTED` (credenciales rechazadas), `DATABASE_UNAVAILABLE` (la BD no existe o no hay permiso), `HOST_UNREACHABLE` (host o puerto sin respuesta), `TLS_FAILED` (fallo de negociación TLS) y `UNKNOWN` (sin clasificar). El `detail` sigue siendo el texto del driver, ahora enriquecido con el diagnóstico que nzpy solo escribía en su logger.

### Descripciones de tool (lo que ve la IA)

- En **inglés**, imperativo, < 200 caracteres.
- Estructura: `"<verbo> <objeto>. <cuándo usar>. <cuándo NO usar>."`
- Ejemplo: `"Execute a SELECT query against Netezza. Use for data retrieval. Do not use for INSERT/UPDATE/DELETE — use the dedicated tools instead."`

Ver [`../roles/dx-engineer.md`](../roles/dx-engineer.md) para guía completa.
