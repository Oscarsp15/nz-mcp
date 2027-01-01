"""Bilingual (ES/EN) message catalog.

Rule: every key MUST have both ``es`` and ``en``. ``test_i18n.py`` enforces parity.
"""

from __future__ import annotations

import locale as _std_locale
import os
from typing import Final, Literal, TypedDict

Locale = Literal["es", "en"]
DEFAULT_LOCALE: Final[Locale] = "en"


class Message(TypedDict):
    es: str
    en: str


MESSAGES: Final[dict[str, Message]] = {
    # GuardRejectedError reasons
    "GUARD_REJECTED.STACKED_NOT_ALLOWED": {
        "es": "No se permiten múltiples sentencias en una sola llamada.",
        "en": "Multiple statements in a single call are not allowed.",
    },
    "GUARD_REJECTED.STATEMENT_NOT_ALLOWED": {
        "es": "El tipo de sentencia '{kind}' no está permitido para el modo '{mode}'.",
        "en": "Statement kind '{kind}' is not allowed for mode '{mode}'.",
    },
    "GUARD_REJECTED.UPDATE_REQUIRES_WHERE": {
        "es": "Las sentencias UPDATE requieren cláusula WHERE.",
        "en": "UPDATE statements require a WHERE clause.",
    },
    "GUARD_REJECTED.DELETE_REQUIRES_WHERE": {
        "es": "Las sentencias DELETE requieren cláusula WHERE.",
        "en": "DELETE statements require a WHERE clause.",
    },
    "GUARD_REJECTED.WHERE_ALWAYS_TRUE": {
        "es": (
            "El predicado WHERE de la sentencia '{kind}' es siempre verdadero, así que "
            "afectaría a todas las filas de la tabla. Si es intencionado, repite la "
            "llamada con confirm_full_table=true."
        ),
        "en": (
            "The WHERE predicate of the '{kind}' statement is always true, so it would "
            "affect every row in the table. If that is intended, repeat the call with "
            "confirm_full_table=true."
        ),
    },
    "GUARD_REJECTED.UNKNOWN_STATEMENT": {
        "es": "No se pudo clasificar la sentencia SQL recibida.",
        "en": "Could not classify the received SQL statement.",
    },
    "GUARD_REJECTED.EMPTY_STATEMENT": {
        "es": "La sentencia SQL está vacía.",
        "en": "The SQL statement is empty.",
    },
    "GUARD_REJECTED.WRONG_STATEMENT_FOR_TOOL": {
        "es": "La tool '{tool}' no acepta sentencias del tipo '{kind}'.",
        "en": "Tool '{tool}' does not accept '{kind}' statements.",
    },
    "GUARD_REJECTED.LIMIT_NOT_A_LITERAL": {
        "es": (
            "El LIMIT de la consulta tiene que ser un literal entero o ALL. nz-mcp acota "
            "el resultado reescribiendo ese valor sobre el SQL original, y no puede "
            "hacerlo con una expresión calculada ni con un parámetro: sustitúyelo por un "
            "número (por ejemplo LIMIT 100) y repite la llamada."
        ),
        "en": (
            "The query's LIMIT must be an integer literal or ALL. nz-mcp bounds the result "
            "by rewriting that value in the original SQL, and cannot do so for a computed "
            "expression or a parameter: replace it with a number (for example LIMIT 100) "
            "and call again."
        ),
    },
    "GUARD_REJECTED.CATALOG_OVERRIDE_REJECTED": {
        "es": (
            "El override de catálogo '{query_id}' del perfil '{profile}' no es una consulta "
            "SELECT de solo lectura, así que no se ejecuta (motivo: {reason})."
        ),
        "en": (
            "Catalog override '{query_id}' of profile '{profile}' is not a read-only SELECT, "
            "so it does not run (reason: {reason})."
        ),
    },
    # One hint per rejection reason: each names the exact profiles.toml key to edit,
    # because nz-mcp cannot fix the user's own config for them (see error_hints).
    "GUARD_REJECTED.CATALOG_OVERRIDE_REJECTED.HINT.NOT_A_SELECT": {
        "es": (
            "Esa entrada es una sentencia {statement_kind}, y un override de catálogo tiene "
            "que devolver filas: solo se admite SELECT (incluidos 'WITH ... SELECT' y las "
            "uniones de SELECT). Corrige catalog_overrides.{query_id} en "
            "[profiles.{profile}] de profiles.toml, o borra la entrada para volver a la "
            "consulta integrada."
        ),
        "en": (
            "That entry is a {statement_kind} statement, and a catalog override has to "
            "return rows: only SELECT is accepted ('WITH ... SELECT' and unions of SELECTs "
            "included). Fix catalog_overrides.{query_id} under [profiles.{profile}] in "
            "profiles.toml, or delete the entry to fall back to the built-in query."
        ),
    },
    "GUARD_REJECTED.CATALOG_OVERRIDE_REJECTED.HINT.SELECT_INTO": {
        "es": (
            "Esa entrada es un 'SELECT ... INTO': materializa una tabla, o sea que escribe. "
            "Quita la cláusula INTO de catalog_overrides.{query_id} en [profiles.{profile}] "
            "de profiles.toml, o borra la entrada para volver a la consulta integrada."
        ),
        "en": (
            "That entry is a 'SELECT ... INTO': it materializes a table, which is a write. "
            "Drop the INTO clause from catalog_overrides.{query_id} under "
            "[profiles.{profile}] in profiles.toml, or delete the entry to fall back to the "
            "built-in query."
        ),
    },
    "GUARD_REJECTED.CATALOG_OVERRIDE_REJECTED.HINT.UNRESOLVED_BD_MARKER": {
        "es": (
            "El único marcador de base de datos que nz-mcp sustituye es '<BD>..' (con los "
            "dos puntos); cualquier otro '<BD>' llegaría al driver sin resolver. Corrígelo "
            "en catalog_overrides.{query_id} de [profiles.{profile}] en profiles.toml."
        ),
        "en": (
            "The only database marker nz-mcp substitutes is '<BD>..' (with the two dots); "
            "any other '<BD>' would reach the driver unresolved. Fix it in "
            "catalog_overrides.{query_id} under [profiles.{profile}] in profiles.toml."
        ),
    },
    "GUARD_REJECTED.CATALOG_OVERRIDE_REJECTED.HINT.GUARD": {
        "es": (
            "sql_guard rechazó ese SQL con el código {reason}, igual que si lo hubieras "
            "enviado por una tool. Corrige catalog_overrides.{query_id} en "
            "[profiles.{profile}] de profiles.toml hasta que sea un SELECT de solo lectura, "
            "o borra la entrada para volver a la consulta integrada."
        ),
        "en": (
            "sql_guard rejected that SQL with code {reason}, exactly as if you had sent it "
            "through a tool. Fix catalog_overrides.{query_id} under [profiles.{profile}] in "
            "profiles.toml until it is a read-only SELECT, or delete the entry to fall back "
            "to the built-in query."
        ),
    },
    "GUARD_REJECTED.PROD_REF_IN_NONPROD": {
        "es": (
            "El SQL referencia identificadores de producción ({refs}) pero el perfil "
            "activo apunta a una base de datos no productiva ({active_database}). "
            "Rechazado para evitar operaciones cross-entorno."
        ),
        "en": (
            "The SQL references production identifiers ({refs}) but the active profile "
            "targets a non-production database ({active_database}). "
            "Rejected to prevent cross-environment operations."
        ),
    },
    "GUARD_REJECTED.ALTER_ACTION_NOT_ALLOWED": {
        "es": (
            "La tool ALTER TABLE recibió una acción no permitida ({action}); solo se "
            "permiten ADD COLUMN, SET/DROP DEFAULT y RENAME COLUMN."
        ),
        "en": (
            "The ALTER TABLE tool received a disallowed action ({action}); only "
            "ADD COLUMN, SET/DROP DEFAULT and RENAME COLUMN are allowed."
        ),
    },
    # Permissions
    "PERMISSION_DENIED.MODE_TOO_LOW": {
        "es": "La operación requiere modo '{required}' pero el perfil tiene '{actual}'.",
        "en": "Operation requires mode '{required}' but the profile has '{actual}'.",
    },
    # Profile / config
    "PROFILE_NOT_FOUND": {
        "es": "No existe el perfil '{profile}'.{hint_es} Crea uno con: nz-mcp add-profile.",
        "en": "Profile '{profile}' does not exist.{hint_en} Create one with: nz-mcp add-profile.",
    },
    "INVALID_CONFIG": {
        "es": "El archivo de configuración es inválido: {detail}",
        "en": "The configuration file is invalid: {detail}",
    },
    "INVALID_DATABASE_NAME": {
        "es": "Nombre de base de datos inválido para interpolación de catálogo: {detail}",
        "en": "Invalid database name for catalog interpolation: {detail}",
    },
    "CONNECTION_FAILED": {
        "es": "No se pudo abrir conexión a Netezza ({host}:{port}/{database}): {detail}",
        "en": "Could not open Netezza connection ({host}:{port}/{database}): {detail}",
    },
    # One actionable hint per connection failure cause (see connection.CAUSE_*).
    "CONNECTION_FAILED.HINT.AUTH_REJECTED": {
        "es": "Netezza rechazó las credenciales del usuario '{user}'. Vuelve a guardar la contraseña con 'nz-mcp add-profile' y comprueba que la cuenta no esté bloqueada o caducada.",
        "en": "Netezza rejected the credentials for user '{user}'. Store the password again with 'nz-mcp add-profile' and check the account is not locked or expired.",
    },
    "CONNECTION_FAILED.HINT.DATABASE_UNAVAILABLE": {
        "es": "La base de datos '{database}' no existe o el usuario '{user}' no tiene permiso sobre ella. Verifica el nombre en el perfil y los grants del usuario.",
        "en": "Database '{database}' does not exist or user '{user}' has no permission on it. Check the name in the profile and the user's grants.",
    },
    "CONNECTION_FAILED.HINT.HOST_UNREACHABLE": {
        "es": "No hubo respuesta de {host}:{port}. Comprueba la VPN, que el host resuelva por DNS y que el puerto esté abierto.",
        "en": "No response from {host}:{port}. Check the VPN, that the host resolves via DNS, and that the port is open.",
    },
    "CONNECTION_FAILED.HINT.TLS_FAILED": {
        "es": "Falló la negociación TLS con {host}:{port}. Revisa 'ca_certs' del perfil o ajusta 'security_level' si el servidor no ofrece SSL.",
        "en": "TLS negotiation with {host}:{port} failed. Review the profile 'ca_certs' or adjust 'security_level' if the server does not offer SSL.",
    },
    "CONNECTION_FAILED.HINT.UNKNOWN": {
        "es": "No se pudo clasificar el fallo de conexión a {host}:{port}/{database}. Ejecuta 'nz-mcp test-connection' y revisa el detalle del driver.",
        "en": "The connection failure against {host}:{port}/{database} could not be classified. Run 'nz-mcp test-connection' and review the driver detail.",
    },
    "NETEZZA_ERROR": {
        "es": "Netezza devolvió un error durante '{operation}': {detail}",
        "en": "Netezza returned an error during '{operation}': {detail}",
    },
    "QUERY_TIMEOUT": {
        "es": (
            "La operación superó el tiempo de espera del socket y se abortó. "
            "Acota el alcance (por ejemplo con 'pattern') o sube 'timeout_s' si la "
            "tool lo admite."
        ),
        "en": (
            "The operation exceeded the socket timeout and was aborted. "
            "Narrow the scope (for example with 'pattern') or raise 'timeout_s' where "
            "the tool supports it."
        ),
    },
    # One hint per Netezza error pattern the AI can actually fix (see error_hints).
    "NETEZZA_ERROR.HINT.MULTI_ROW_VALUES": {
        "es": "Netezza no acepta listas VALUES de varias filas. Inserta con nz_insert (que emite un único UNION ALL) o con nz_insert_select.",
        "en": "Netezza does not accept multi-row VALUES lists. Insert with nz_insert (it emits a single UNION ALL) or with nz_insert_select.",
    },
    "NETEZZA_ERROR.HINT.RELATION_NOT_FOUND": {
        "es": "La relación no existe en la base de datos activa. Comprueba el nombre con nz_list_tables y cualifícalo como BD.ESQUEMA.TABLA si vive en otra base.",
        "en": "The relation does not exist in the active database. Check the name with nz_list_tables and qualify it as DB.SCHEMA.TABLE if it lives in another database.",
    },
    "NETEZZA_ERROR.HINT.ATTRIBUTE_NOT_FOUND": {
        "es": "Esa columna no existe. Pide los nombres exactos con nz_describe_table, que funciona con tablas, vistas y vistas de catálogo (`_V_*`), antes de reintentar.",
        "en": "That column does not exist. Get the exact names with nz_describe_table, which works for tables, views and `_V_*` catalog views, before retrying.",
    },
    "NETEZZA_ERROR.HINT.PERMISSION_DENIED": {
        "es": "El usuario de Netezza del perfil no tiene el privilegio necesario. nz-mcp no puede concederlo: mira con qué usuario operas con nz_current_profile y pide el grant a un DBA.",
        "en": "The profile's Netezza user lacks the required privilege. nz-mcp cannot grant it: check which user you are running as with nz_current_profile and ask a DBA for the grant.",
    },
    # Tool input validation
    "UNKNOWN_TOOL": {
        "es": "La herramienta «{tool}» no está registrada.",
        "en": "The tool '{tool}' is not registered.",
    },
    "UNKNOWN_TOOL.HINT": {
        "es": "Consulta tools/list y repite la llamada con un nombre del catálogo actual.",
        "en": "Call tools/list and retry with a name from the current catalog.",
    },
    "INVALID_INPUT": {
        "es": "Argumento inválido: {detail}",
        "en": "Invalid argument: {detail}",
    },
    "INVALID_INPUT.HINT.MISSING_FIELDS": {
        "es": "Faltan argumentos obligatorios: {fields}. Añádelos y repite la llamada.",
        "en": "Missing required arguments: {fields}. Add them and call the tool again.",
    },
    "INVALID_INPUT.HINT.UNEXPECTED_FIELDS": {
        "es": "Argumentos no reconocidos: {fields}. La tool los rechaza; quítalos o usa el nombre del esquema de entrada.",
        "en": "Unknown arguments: {fields}. The tool rejects them; drop them or use the name from its input schema.",
    },
    "OBJECT_NOT_FOUND": {
        "es": "Objeto no encontrado: {detail}",
        "en": "Object not found: {detail}",
    },
    "OBJECT_NOT_FOUND.HINT.TABLE": {
        "es": "Lista los nombres reales con nz_list_tables(database='{database}', schema='{schema}'); Netezza guarda los identificadores en mayúsculas salvo que se crearan entrecomillados.",
        "en": "List the real names with nz_list_tables(database='{database}', schema='{schema}'); Netezza stores identifiers in upper case unless they were created quoted.",
    },
    "OBJECT_NOT_FOUND.HINT.PROCEDURE": {
        "es": "Lista los procedimientos reales con nz_list_procedures(database='{database}', schema='{schema}'); el nombre debe coincidir con el catálogo, incluidas mayúsculas.",
        "en": "List the real procedures with nz_list_procedures(database='{database}', schema='{schema}'); the name must match the catalog, casing included.",
    },
    # Auth
    "KEYRING_UNAVAILABLE": {
        "es": "El backend de keyring no está disponible en este sistema.",
        "en": "The keyring backend is unavailable on this system.",
    },
    # The guide for the person, in the CLI and ``doctor``. ``{command}`` is the install-manager
    # specific way to add ``keyrings.alt`` (see ``error_hints.keyring_unavailable_hints``).
    "KEYRING_UNAVAILABLE.HINT": {
        "es": (
            "Es típico de WSL o de Linux sin escritorio ni Secret Service: sin un backend de "
            "credenciales nz-mcp no puede guardar ni leer la password de Netezza. Hay dos "
            "salidas. Rápida: instala keyrings.alt en el mismo entorno que nz-mcp con "
            "`{command}` y repite; ojo, la password queda en un archivo local SIN cifrar. "
            "Segura: instala gnome-keyring y libsecret (en Ubuntu: "
            "`sudo apt install gnome-keyring libsecret-1-0`), arranca el daemon D-Bus de tu "
            "sesión y desbloquea el keyring."
        ),
        "en": (
            "This is typical of WSL or Linux without a desktop or Secret Service: without a "
            "credential backend nz-mcp can neither store nor read the Netezza password. There "
            "are two ways out. Quick: install keyrings.alt in the same environment as nz-mcp "
            "with `{command}` and retry; note the password is then kept in a local file "
            "WITHOUT encryption. Secure: install gnome-keyring and libsecret (on Ubuntu: "
            "`sudo apt install gnome-keyring libsecret-1-0`), start your session's D-Bus "
            "daemon and unlock the keyring."
        ),
    },
    # What the MCP client gets instead: short (ADR 0023) and deliberately without commands.
    # A client with a shell could run them itself and leave a plain-text password behind, and
    # choosing between that and a secure keyring is the person's call.
    "KEYRING_UNAVAILABLE.HINT.CLIENT": {
        "es": (
            "No hay backend de credenciales (típico de WSL o Linux sin escritorio). No instales "
            "nada ni ejecutes comandos: elegir entre password en texto plano o un keyring "
            "seguro es decisión de la persona. Explícale el problema, dile que corra "
            "`nz-mcp doctor` y consúltale antes de actuar."
        ),
        "en": (
            "There is no credential backend (typical of WSL or Linux without a desktop). Do "
            "not install anything or run commands: choosing between a plain-text password and "
            "a secure keyring is the person's decision. Explain the problem, tell them to run "
            "`nz-mcp doctor` and ask them before acting."
        ),
    },
    "CREDENTIAL_NOT_FOUND": {
        "es": "No se encontró credencial para el perfil '{profile}'.",
        "en": "No credential found for profile '{profile}'.",
    },
    "SECTION_NOT_FOUND": {
        "es": "La sección solicitada no existe en el cuerpo del procedimiento (section={section}).",
        "en": "The requested section does not exist in the procedure body (section={section}).",
    },
    "OVERLOAD_AMBIGUOUS": {
        "es": "Hay varias sobrecargas para el procedimiento '{procedure}'; indica proceduresignature.",
        "en": "Multiple overloads exist for procedure '{procedure}'; specify proceduresignature.",
    },
    "PROCEDURE_ALREADY_EXISTS": {
        "es": "El procedimiento ya existe en el destino (database={database}, schema={schema}, "
        "procedure={procedure}).",
        "en": "The procedure already exists on the target (database={database}, schema={schema}, "
        "procedure={procedure}).",
    },
    "CONFIRM_REQUIRED": {
        "es": "Se requiere confirm=true para ejecutar la mutación con dry_run=false.",
        "en": "confirm=true is required to run the mutation with dry_run=false.",
    },
    "JOB_LIMIT_REACHED": {
        "es": (
            "Se alcanzó el máximo de jobs asíncronos simultáneos ({detail}). "
            "Espera a que termine uno antes de lanzar otro."
        ),
        "en": (
            "Maximum concurrent async jobs reached ({detail}). "
            "Wait for one to finish before launching another."
        ),
    },
    "JOB_NOT_FOUND": {
        "es": "Job no encontrado: {detail}",
        "en": "Job not found: {detail}",
    },
    "RESPONSE_TOO_LARGE": {
        "es": (
            "La respuesta excede el límite ({size_kb} KB > {cap_kb} KB). "
            "Filtra por kinds o usa nz_get_procedure_section."
        ),
        "en": (
            "Response exceeds the cap ({size_kb} KB > {cap_kb} KB). "
            "Filter by kinds or use nz_get_procedure_section."
        ),
    },
    "INPUT_TOO_BROAD": {
        "es": (
            "La búsqueda no está lo bastante acotada para un escaneo de catálogo: acótala "
            "antes de reintentarla."
        ),
        "en": "The search is not narrow enough for a catalog scan: narrow it before retrying.",
    },
    # Hints
    "HINT.RESULT_TRUNCATED_BY_ROWS": {
        "es": "Resultado truncado en {n} filas. Añade WHERE o LIMIT para refinar.",
        "en": "Result truncated at {n} rows. Add WHERE or LIMIT to refine.",
    },
    "HINT.TIMEOUT_NEAR": {
        "es": "La query tardó {ms}ms, cerca del timeout. Considera filtrar más.",
        "en": "Query took {ms}ms, near timeout. Consider filtering further.",
    },
    "HINT.RESULT_TRUNCATED_BY_BYTES": {
        "es": "Resultado truncado por tamaño de salida (~{max_kb} KB). Use SELECT con menos columnas o filtre.",
        "en": "Result truncated by output size (~{max_kb} KB). Use an explicit SELECT with fewer columns or add filters.",
    },
    "HINT.RESULT_TRUNCATED_BY_TIMEOUT": {
        "es": "Se alcanzó el límite de tiempo ({timeout_s}s). El resultado puede estar incompleto.",
        "en": "Execution time limit ({timeout_s}s) was reached. The result may be incomplete.",
    },
    "HINT.PROCEDURE_LIST_TRUNCATED": {
        "es": "Lista truncada en {n} de {total} procedimientos. Acota con 'pattern' o sube 'max_rows' (máx {cap}).",
        "en": "List truncated at {n} of {total} procedures. Narrow it with 'pattern' or raise 'max_rows' (max {cap}).",
    },
    "HINT.CATALOG_SCAN_TIMEOUT": {
        "es": "El escaneo de catálogo superó {timeout_s}s. Acota con 'pattern' o sube 'timeout_s' (máx {cap}).",
        "en": "The catalog scan exceeded {timeout_s}s. Narrow it with 'pattern' or raise 'timeout_s' (max {cap}).",
    },
    "HINT.FIND_TABLE_REFERENCES_LARGE_SCAN": {
        "es": "El escaneo abarcó {scanned} procedimientos (umbral {threshold}); puede tardar. Acota con 'pattern' o con 'max_procedures' (tope {cap}).",
        "en": "The scan covered {scanned} procedures (threshold {threshold}); it can be slow. Narrow it with 'pattern' or 'max_procedures' (cap {cap}).",
    },
    "HINT.FIND_TABLE_REFERENCES_TIMEOUT": {
        "es": "Se alcanzó el límite de {timeout_s}s durante el escaneo; el resultado puede estar incompleto. Acota con 'pattern' o sube 'timeout_s' (máx {cap}).",
        "en": "The {timeout_s}s limit was reached mid-scan; results may be incomplete. Narrow it with 'pattern' or raise 'timeout_s' (max {cap}).",
    },
    # One hint per way an INPUT_TOO_BROAD scan can be narrowed, named after the tool that
    # raises it: the shared message states the fact, the hint carries the escape.
    "HINT.INPUT_TOO_BROAD.PATTERN_MATCHES_EVERYTHING": {
        "es": (
            "El patrón '{pattern}' solo tiene comodines, así que abarcaría todas las bases "
            "visibles. Pasa 'database' para acotar a una base, o un patrón con algún "
            "carácter literal (por ejemplo 'ventas%')."
        ),
        "en": (
            "The pattern '{pattern}' holds only wildcards, so it would cover every visible "
            "database. Pass 'database' to limit it to one database, or a pattern with at "
            "least one literal character (for example 'ventas%')."
        ),
    },
    "HINT.INPUT_TOO_BROAD.NARROW_PROCEDURE_PATTERN": {
        "es": (
            "Refina la búsqueda con el parámetro 'pattern' o baja 'max_procedures' (tope {cap})."
        ),
        "en": "Narrow it with the 'pattern' parameter or lower 'max_procedures' (cap {cap}).",
    },
    "HINT.TABLE_LIST_TRUNCATED": {
        "es": "Lista truncada en {n} de {total} tablas. Acota con 'pattern' o sube 'max_rows' (máx {cap}).",
        "en": "List truncated at {n} of {total} tables. Narrow it with 'pattern' or raise 'max_rows' (max {cap}).",
    },
    "HINT.VIEW_LIST_TRUNCATED": {
        "es": "Lista truncada en {n} de {total} vistas. Acota con 'pattern' o sube 'max_rows' (máx {cap}).",
        "en": "List truncated at {n} of {total} views. Narrow it with 'pattern' or raise 'max_rows' (max {cap}).",
    },
    "HINT.PARTITION_SUMMARY_TRUNCATED": {
        "es": "Resumen truncado en {n} de {total} particiones. Sube 'max_rows' (máx {cap}) para ver el resto.",
        "en": "Summary truncated at {n} of {total} partitions. Raise 'max_rows' (max {cap}) to see the rest.",
    },
    "HINT.PARTITION_COLUMN_TOO_MANY_VALUES": {
        "es": "La columna '{column}' tiene {cap} o más valores distintos, así que no parece una columna de partición/periodo. Comprueba el nombre exacto con nz_describe_table.",
        "en": "Column '{column}' has {cap} or more distinct values, so it does not look like a partition/period column. Check the exact name with nz_describe_table.",
    },
    "HINT.SCHEMA_LIST_TRUNCATED": {
        "es": "Lista truncada en {n} de {total} esquemas. Acota con 'pattern' o sube 'max_rows' (máx {cap}).",
        "en": "List truncated at {n} of {total} schemas. Narrow it with 'pattern' or raise 'max_rows' (max {cap}).",
    },
    "HINT.DATABASE_LIST_TRUNCATED": {
        "es": "Lista truncada en {n} de {total} bases de datos. Acota con 'pattern' o sube 'max_rows' (máx {cap}).",
        "en": "List truncated at {n} of {total} databases. Narrow it with 'pattern' or raise 'max_rows' (max {cap}).",
    },
    "HINT.TABLE_SEARCH_TRUNCATED": {
        "es": "Resultado truncado en {n} coincidencias. Acota con 'database' o 'schema_pattern', o sube 'max_rows' (máx {cap}).",
        "en": "Result truncated at {n} matches. Narrow it with 'database' or 'schema_pattern', or raise 'max_rows' (max {cap}).",
    },
    "HINT.COLUMN_SEARCH_TRUNCATED": {
        "es": (
            "Resultado truncado en {n} de {total} columnas. Acota con 'schema_pattern' o "
            "'table_pattern', o sube 'max_rows' (máx {cap})."
        ),
        "en": (
            "Result truncated at {n} of {total} columns. Narrow it with 'schema_pattern' or "
            "'table_pattern', or raise 'max_rows' (max {cap})."
        ),
    },
    "HINT.CONSTRAINT_LIST_TRUNCATED": {
        "es": (
            "Lista truncada en {n} de {total} constraints. Acota con 'table' o sube "
            "'max_rows' (máx {cap})."
        ),
        "en": (
            "List truncated at {n} of {total} constraints. Narrow it with 'table' or raise "
            "'max_rows' (max {cap})."
        ),
    },
    "HINT.PROCEDURE_DDL_TRUNCATED": {
        "es": "DDL truncado a {returned_kb} KB de {total_kb} KB (tope max_bytes={max_kb} KB). Llama a nz_get_procedure_size para dimensionar el SP y lee el resto con nz_get_procedure_section(section='range', from_line={from_line}, to_line={to_line}), avanzando de {step} en {step} líneas.",
        "en": "DDL truncated to {returned_kb} KB of {total_kb} KB (max_bytes cap {max_kb} KB). Call nz_get_procedure_size to size the SP up and read the rest with nz_get_procedure_section(section='range', from_line={from_line}, to_line={to_line}), advancing {step} lines at a time.",
    },
    "HINT.PROFILE_TOP_VALUES_LIMITED": {
        "es": "Mostrando los {shown} valores más frecuentes de {distinct} distintos. Sube 'top_n' (máx {cap}) para ver más.",
        "en": "Showing the top {shown} of {distinct} distinct values. Raise 'top_n' (max {cap}) to see more.",
    },
    "HINT.DUPLICATE_GROUPS_TRUNCATED": {
        "es": "Muestra truncada a {shown} de {groups} grupos duplicados. Sube 'limit' (máx {cap}) para ver más.",
        "en": "Sample truncated to {shown} of {groups} duplicate groups. Raise 'limit' (max {cap}) to see more.",
    },
    "HINT.TABLE_STATS_BATCH_TRUNCATED": {
        "es": "Mostrando las {n} tablas mayores de {total} en el esquema. Sube 'top_n' (máx {cap}) para incluir más.",
        "en": "Showing the {n} largest of {total} tables in the schema. Raise 'top_n' (max {cap}) to include more.",
    },
    "NOTE.DDL_RECONSTRUCTED": {
        "es": "DDL reconstruido desde catálogo (SHOW TABLE no disponible en este servidor).",
        "en": "DDL reconstructed from catalogs (SHOW TABLE not available on this server).",
    },
    "NOTE.DDL_RECONSTRUCTED_DETAIL": {
        "es": "DDL reconstruido desde _v_relation_column + _v_table_dist_map + restricciones de catálogo.",
        "en": "DDL reconstructed from _v_relation_column + _v_table_dist_map + catalog constraints.",
    },
    "NOTE.DDL_WITH_DATA_CAVEAT": {
        "es": "Las cláusulas WITH DATA / STATISTICS pueden diferir del CREATE original.",
        "en": "WITH DATA / STATISTICS clauses may differ from the original CREATE.",
    },
    "EXPORT_DDL.SUMMARY_LINE": {
        "es": "DDL exportado: {object_type} {schema}.{name} ({duration_ms} ms). El bloque resource incluye el texto SQL.",
        "en": "Exported DDL: {object_type} {schema}.{name} ({duration_ms} ms). The resource block holds the SQL text.",
    },
    "EXPORT_DDL.WROTE_FILE": {
        "es": "Archivo escrito: {path} ({bytes_written} bytes, sha256={sha256}).",
        "en": "File written: {path} ({bytes_written} bytes, sha256={sha256}).",
    },
    # nz-mcp profile lifecycle (CLI wizard: add-profile / remove-profile)
    "CLI.PROFILE_ALREADY_EXISTS": {
        "es": "El perfil '{profile}' ya existe en {path}.",
        "en": "Profile '{profile}' already exists in {path}.",
    },
    "CLI.PROFILE_OVERWRITE_CONFIRM": {
        "es": (
            "¿Sobrescribirlo? Se reemplazarán host, puerto, base de datos, usuario, "
            "modo y password; el resto de campos del perfil se conserva"
        ),
        "en": (
            "Overwrite it? Host, port, database, user, mode and password will be "
            "replaced; every other profile field is kept"
        ),
    },
    "CLI.PROFILE_OVERWRITE_CANCELLED": {
        "es": (
            "Cancelado: el perfil '{profile}' no se ha modificado. "
            "Cambia campos sueltos con: nz-mcp edit-profile {profile} --mode read. "
            "Bórralo con: nz-mcp remove-profile {profile}."
        ),
        "en": (
            "Cancelled: profile '{profile}' was left unchanged. "
            "Change single fields with: nz-mcp edit-profile {profile} --mode read. "
            "Delete it with: nz-mcp remove-profile {profile}."
        ),
    },
    "CLI.PROFILE_SAVED": {
        "es": "Perfil '{profile}' guardado en {path}.",
        "en": "Profile '{profile}' saved to {path}.",
    },
    "CLI.PROFILE_NEXT_STEP": {
        "es": "Siguiente paso: prueba la conexión con: nz-mcp test-connection --profile {profile}",
        "en": "Next step: verify the connection with: nz-mcp test-connection --profile {profile}",
    },
    "CLI.PROFILE_REMOVE_CONFIRM": {
        "es": "Se borrará el perfil '{profile}' de {path} y su password del keyring. ¿Continuar?",
        "en": (
            "Profile '{profile}' will be deleted from {path} and its password removed "
            "from the keyring. Continue?"
        ),
    },
    "CLI.CONFIRM_NO_TTY": {
        "es": (
            "No se pudo hacer la pregunta de confirmación: no hay terminal disponible. "
            "Vuelve a ejecutar el comando con --yes para continuar sin confirmar."
        ),
        "en": (
            "The confirmation question could not be asked: no terminal is available. "
            "Re-run the command with --yes to continue without confirming."
        ),
    },
    "CLI.PROFILE_REMOVE_CANCELLED": {
        "es": "Cancelado: el perfil '{profile}' sigue configurado.",
        "en": "Cancelled: profile '{profile}' is still configured.",
    },
    "CLI.PROFILE_REMOVED": {
        "es": "Perfil '{profile}' eliminado de {path}.",
        "en": "Profile '{profile}' removed from {path}.",
    },
    "CLI.PROFILE_PASSWORD_DELETED": {
        "es": "Password del perfil '{profile}' borrada del keyring.",
        "en": "Password of profile '{profile}' deleted from the keyring.",
    },
    "CLI.PROFILE_PASSWORD_DELETE_FAILED": {
        "es": (
            "No se pudo borrar la password del perfil '{profile}' del keyring: {detail}. "
            "Bórrala a mano en el gestor de credenciales del sistema."
        ),
        "en": (
            "Could not delete the password of profile '{profile}' from the keyring: {detail}. "
            "Delete it by hand in your OS credential manager."
        ),
    },
    "CLI.ACTIVE_PROFILE_CLEARED": {
        "es": (
            "Era el perfil activo: ya no hay ninguno. Si queda más de un perfil, elige cuál "
            "usar con la variable NZ_MCP_PROFILE o con el campo 'active' de {path}."
        ),
        "en": (
            "It was the active profile: there is none now. If more than one profile remains, "
            "pick one with the NZ_MCP_PROFILE variable or the 'active' field in {path}."
        ),
    },
    "CLI.PROFILE_SWITCHED": {
        "es": (
            "Perfil activo: '{profile}' (modo {mode}). Los procesos nz-mcp que arranques "
            "a partir de ahora lo usarán."
        ),
        "en": (
            "Active profile: '{profile}' (mode {mode}). Every nz-mcp process you start "
            "from now on will use it."
        ),
    },
    # nz-mcp init / add-profile (guided wizard: one explanation per non-obvious concept)
    "CLI.INIT_INTRO": {
        "es": "Esto crea el primer perfil. La password irá al keyring de tu sistema operativo.",
        "en": "This creates the first profile. The password goes to your OS keyring.",
    },
    "CLI.INIT_NAME_PROMPT": {
        "es": "Nombre del perfil",
        "en": "Profile name",
    },
    "CLI.WIZARD_INTRO": {
        "es": (
            "Configurando el perfil '{profile}'. Nada se guarda hasta el final: primero "
            "pregunto los datos, después los valido contra Netezza."
        ),
        "en": (
            "Configuring profile '{profile}'. Nothing is saved until the end: I ask for the "
            "data first, then validate it against Netezza."
        ),
    },
    "CLI.WIZARD_HOST_PROMPT": {
        "es": "Host de Netezza",
        "en": "Netezza host",
    },
    "CLI.WIZARD_PORT_PROMPT": {
        "es": "Puerto",
        "en": "Port",
    },
    "CLI.WIZARD_DATABASE_EXPLAIN": {
        "es": (
            "La base de datos por defecto es contra la que se resuelven los nombres sin "
            "calificar; puedes cambiarla luego sin rehacer el perfil."
        ),
        "en": (
            "The default database is the one unqualified names resolve against; you can "
            "change it later without recreating the profile."
        ),
    },
    "CLI.WIZARD_DATABASE_PROMPT": {
        "es": "Base de datos por defecto",
        "en": "Default database",
    },
    "CLI.WIZARD_USER_PROMPT": {
        "es": "Usuario",
        "en": "User",
    },
    "CLI.WIZARD_PASSWORD_EXPLAIN": {
        "es": "La password nunca se escribe en profiles.toml: se guarda en el keyring del SO.",
        "en": "The password is never written to profiles.toml: it is stored in the OS keyring.",
    },
    "CLI.WIZARD_PASSWORD_PROMPT": {
        "es": "Password",
        "en": "Password",
    },
    "CLI.WIZARD_MODE_EXPLAIN": {
        "es": (
            "El modo limita lo que la IA podrá hacer con este perfil: 'read' solo consultas, "
            "'write' añade escritura de datos (INSERT/UPDATE/DELETE), 'admin' añade DDL "
            "(CREATE/ALTER/DROP). El modo no otorga permisos en Netezza: solo recorta los "
            "que ya tenga tu usuario."
        ),
        "en": (
            "The mode limits what the AI may do with this profile: 'read' queries only, "
            "'write' adds data writes (INSERT/UPDATE/DELETE), 'admin' adds DDL "
            "(CREATE/ALTER/DROP). The mode grants no Netezza privilege: it only narrows the "
            "ones your user already has."
        ),
    },
    "CLI.WIZARD_MODE_PROMPT": {
        "es": "Modo (read|write|admin)",
        "en": "Mode (read|write|admin)",
    },
    "CLI.WIZARD_MODE_INVALID": {
        "es": "Modo inválido: {value}. Usa read, write o admin.",
        "en": "Invalid mode: {value}. Use read, write or admin.",
    },
    "CLI.WIZARD_SECURITY_EXPLAIN": {
        "es": (
            "El nivel de seguridad decide si la conexión viaja cifrada (TLS): 0 prefiere sin "
            "cifrar, 1 solo sin cifrar (red de laboratorio), 2 prefiere cifrado y cae a claro "
            "si el servidor no lo ofrece (recomendado), 3 exige cifrado (SaaS/nube)."
        ),
        "en": (
            "The security level decides whether the connection is encrypted (TLS): 0 prefers "
            "unsecured, 1 unsecured only (lab network), 2 prefers encryption and falls back to "
            "cleartext when the server offers none (recommended), 3 requires encryption "
            "(SaaS/cloud)."
        ),
    },
    "CLI.WIZARD_SECURITY_PROMPT": {
        "es": "Nivel de seguridad de la conexión (0-3)",
        "en": "Connection security level (0-3)",
    },
    "CLI.WIZARD_SECURITY_INVALID": {
        "es": "Nivel de seguridad inválido: {value}. Usa un entero de 0 a 3.",
        "en": "Invalid security level: {value}. Use an integer from 0 to 3.",
    },
    "CLI.WIZARD_CA_CERTS_EXPLAIN": {
        "es": (
            "Un bundle CA (archivo PEM) permite verificar el certificado del servidor. Sin él "
            "el canal sigue cifrado, pero no se comprueba con quién hablas. Es opcional: pulsa "
            "Enter para omitirlo."
        ),
        "en": (
            "A CA bundle (PEM file) lets nz-mcp verify the server certificate. Without it the "
            "channel is still encrypted, but you do not check who you are talking to. It is "
            "optional: press Enter to skip it."
        ),
    },
    "CLI.WIZARD_CA_CERTS_PROMPT": {
        "es": "Ruta al bundle CA en PEM (Enter para omitir)",
        "en": "Path to the PEM CA bundle (Enter to skip)",
    },
    "CLI.WIZARD_PORT_INVALID": {
        "es": "Puerto inválido: {value}. Usa un número entre 1 y 65535.",
        "en": "Invalid port: {value}. Use a number between 1 and 65535.",
    },
    # The six tasks nz-mcp help lists, in a fixed order. Written by hand, not
    # derived from typer (that derivation is what this decision spends): the label is the
    # verb the task list shows, the description is the sentence under the highlighted one.
    "CLI.MENU.TASK.CONNECT.LABEL": {
        "es": "Configurar una conexión",
        "en": "Set up a connection",
    },
    "CLI.MENU.TASK.CONNECT.DESCRIPTION": {
        "es": "Host, base de datos, usuario y contraseña.",
        "en": "Host, database, user and password.",
    },
    "CLI.MENU.TASK.PROFILES.LABEL": {
        "es": "Ver perfiles",
        "en": "View profiles",
    },
    "CLI.MENU.TASK.PROFILES.DESCRIPTION": {
        "es": "Lista los perfiles configurados y a qué apunta cada uno.",
        "en": "List the configured profiles and what each one points to.",
    },
    "CLI.MENU.TASK.TEST.LABEL": {
        "es": "Probar la conexión",
        "en": "Test the connection",
    },
    "CLI.MENU.TASK.TEST.DESCRIPTION": {
        "es": "Comprueba que el perfil activo llega a Netezza.",
        "en": "Check that the active profile reaches Netezza.",
    },
    "CLI.MENU.TASK.SERVE.LABEL": {
        "es": "Iniciar el servidor MCP",
        "en": "Start the MCP server",
    },
    "CLI.MENU.TASK.SERVE.DESCRIPTION": {
        "es": "Arranca el servidor para tu cliente de IA.",
        "en": "Start the server for your AI client.",
    },
    "CLI.MENU.TASK.DOCTOR.LABEL": {
        "es": "Diagnosticar la instalación",
        "en": "Diagnose the install",
    },
    "CLI.MENU.TASK.DOCTOR.DESCRIPTION": {
        "es": "Revisa versión, perfiles y credenciales, sin tocar Netezza.",
        "en": "Check version, profiles and credentials, without touching Netezza.",
    },
    "CLI.MENU.TASK.TOOLS.LABEL": {
        "es": "Ver herramientas",
        "en": "View tools",
    },
    "CLI.MENU.TASK.TOOLS.DESCRIPTION": {
        "es": "Lista las herramientas que el servidor ofrece al asistente.",
        "en": "List the tools the server offers the assistant.",
    },
    # ``nz-mcp help``: the one heading and the one row format it shows.
    "CLI.MENU_HELP_MODAL.TITLE": {
        "es": "Tareas y su comando",
        "en": "Tasks and their command",
    },
    "CLI.MENU_HELP_MODAL.UNAVAILABLE": {
        "es": "no disponible",
        "en": "not available",
    },
    # Validation ladder run before persisting the profile
    "CLI.VALIDATE_ASK": {
        "es": (
            "¿Valido el perfil contra Netezza antes de guardarlo? Necesita red o VPN; si "
            "respondes que no, se guarda sin comprobar"
        ),
        "en": (
            "Validate the profile against Netezza before saving it? It needs network or VPN; "
            "answering no saves it unchecked"
        ),
    },
    "CLI.VALIDATE_HEADER": {
        "es": "Validando en tres niveles (todavía no se ha guardado nada):",
        "en": "Validating in three levels (nothing has been saved yet):",
    },
    # Shown while a ladder level is running; the result line below replaces it.
    "CLI.VALIDATE_CONNECT_RUNNING": {
        "es": "1/3 Conexión: abriendo sesión contra {host}:{port}",
        "en": "1/3 Connection: opening the session to {host}:{port}",
    },
    "CLI.VALIDATE_CATALOG_RUNNING": {
        "es": "2/3 Lectura del catálogo: consultando las bases de datos visibles",
        "en": "2/3 Catalog read: querying the visible databases",
    },
    "CLI.VALIDATE_DATABASE_RUNNING": {
        "es": "3/3 Visibilidad en {database}: consultando los esquemas",
        "en": "3/3 Visibility in {database}: querying the schemas",
    },
    "CLI.TEST_CONNECTION_RUNNING": {
        "es": "Conectando con {host}:{port} como {user}",
        "en": "Connecting to {host}:{port} as {user}",
    },
    "CLI.VALIDATE_CONNECT_OK": {
        "es": "1/3 Conexión: OK — Netezza responde: {detail}",
        "en": "1/3 Connection: OK — Netezza answers: {detail}",
    },
    "CLI.VALIDATE_CONNECT_FAIL": {
        "es": (
            "1/3 Conexión: FALLA — {detail}. Significa que no se pudo abrir la sesión: revisa "
            "host, puerto, usuario, password, la VPN y el nivel de seguridad."
        ),
        "en": (
            "1/3 Connection: FAIL — {detail}. It means the session could not be opened: check "
            "host, port, user, password, the VPN and the security level."
        ),
    },
    "CLI.VALIDATE_CATALOG_OK": {
        "es": "2/3 Lectura del catálogo: OK — el usuario ve {count} bases de datos.",
        "en": "2/3 Catalog read: OK — the user sees {count} databases.",
    },
    "CLI.VALIDATE_CATALOG_FAIL": {
        "es": (
            "2/3 Lectura del catálogo: FALLA — {detail}. Significa que la sesión abre pero la "
            "consulta a _v_database no funciona: revisa los permisos de lectura del catálogo."
        ),
        "en": (
            "2/3 Catalog read: FAIL — {detail}. It means the session opens but the _v_database "
            "query does not work: check the catalog read privileges."
        ),
    },
    "CLI.VALIDATE_CATALOG_EMPTY": {
        "es": (
            "2/3 Lectura del catálogo: FALLA — el usuario no ve ninguna base de datos. La "
            "cuenta existe pero no tiene permisos reales de lectura: pídeselos al DBA."
        ),
        "en": (
            "2/3 Catalog read: FAIL — the user sees no database at all. The account exists but "
            "holds no real read privilege: ask your DBA for one."
        ),
    },
    "CLI.VALIDATE_CATALOG_SKIPPED": {
        "es": "2/3 Lectura del catálogo: omitido porque falló el nivel anterior.",
        "en": "2/3 Catalog read: skipped because the previous level failed.",
    },
    "CLI.VALIDATE_DATABASE_OK": {
        "es": "3/3 Visibilidad en {database}: OK — el usuario ve {count} esquemas.",
        "en": "3/3 Visibility in {database}: OK — the user sees {count} schemas.",
    },
    "CLI.VALIDATE_DATABASE_FAIL": {
        "es": (
            "3/3 Visibilidad en {database}: FALLA — {detail}. Significa que no se pudieron "
            "listar los esquemas de esa base: comprueba que el nombre existe y que tu usuario "
            "puede leerla."
        ),
        "en": (
            "3/3 Visibility in {database}: FAIL — {detail}. It means the schemas of that "
            "database could not be listed: check that the name exists and that your user can "
            "read it."
        ),
    },
    "CLI.VALIDATE_DATABASE_EMPTY": {
        "es": (
            "3/3 Visibilidad en {database}: FALLA — el usuario no ve ningún esquema ahí. "
            "Conecta bien, pero no tiene GRANT sobre nada de esa base: pide permisos o elige "
            "otra base por defecto."
        ),
        "en": (
            "3/3 Visibility in {database}: FAIL — the user sees no schema there. It connects "
            "fine but holds no GRANT on anything in that database: ask for privileges or pick "
            "another default database."
        ),
    },
    "CLI.VALIDATE_DATABASE_SKIPPED": {
        "es": "3/3 Visibilidad en {database}: omitido porque falló un nivel anterior.",
        "en": "3/3 Visibility in {database}: skipped because an earlier level failed.",
    },
    "CLI.VALIDATE_ALL_OK": {
        "es": "Validación completa: los tres niveles han pasado.",
        "en": "Validation complete: the three levels passed.",
    },
    "CLI.VALIDATE_NOT_RUN": {
        "es": "Validación omitida: el perfil se guarda sin comprobar.",
        "en": "Validation skipped: the profile is saved unchecked.",
    },
    "CLI.VALIDATE_MENU": {
        "es": (
            "Nada de lo que has escrito se pierde. Puedes: [r] reintentar, [c] corregir un "
            "campo, [g] guardar de todos modos, [x] cancelar."
        ),
        "en": (
            "Nothing you typed is lost. You can: [r] retry, [c] fix one field, [g] save "
            "anyway, [x] cancel."
        ),
    },
    "CLI.VALIDATE_MENU_PROMPT": {
        "es": "Opción [r/c/g/x]",
        "en": "Choice [r/c/g/x]",
    },
    "CLI.VALIDATE_MENU_INVALID": {
        "es": "Opción no válida: {value}. Usa r, c, g o x.",
        "en": "Invalid choice: {value}. Use r, c, g or x.",
    },
    "CLI.VALIDATE_FIELD_PROMPT": {
        "es": "Campo a corregir ({fields})",
        "en": "Field to fix ({fields})",
    },
    "CLI.VALIDATE_FIELD_INVALID": {
        "es": "Campo desconocido: {value}. Campos válidos: {fields}.",
        "en": "Unknown field: {value}. Valid fields: {fields}.",
    },
    "CLI.VALIDATE_SAVED_ANYWAY": {
        "es": (
            "Guardado pese al fallo de validación: es lo normal si aún no tienes la VPN "
            "levantada. Cuando la tengas: nz-mcp test-connection --profile {profile}"
        ),
        "en": (
            "Saved despite the failed validation: that is expected when the VPN is not up "
            "yet. Once it is: nz-mcp test-connection --profile {profile}"
        ),
    },
    "CLI.WIZARD_CANCELLED": {
        "es": "Cancelado: no se ha escrito nada en {path} ni en el keyring.",
        "en": "Cancelled: nothing was written to {path} nor to the keyring.",
    },
    "CLI.CLAUDE_CONFIG_HEADER": {
        "es": (
            "Último paso — pega esto en claude_desktop_config.json (Claude Desktop > Ajustes > "
            "Desarrollador > Editar configuración) y reinicia Claude Desktop:"
        ),
        "en": (
            "Last step — paste this into claude_desktop_config.json (Claude Desktop > Settings "
            "> Developer > Edit config) and restart Claude Desktop:"
        ),
    },
    "CLI.CLAUDE_CONFIG_PATH_PLACEHOLDER": {
        "es": "<ruta absoluta de nz-mcp>",
        "en": "<absolute path to nz-mcp>",
    },
    "CLI.CLAUDE_CONFIG_PATH_UNKNOWN": {
        "es": (
            "No se ha podido determinar la ruta del ejecutable, así que 'command' lleva un "
            "marcador. Obtén la ruta con '{command}' y sustitúyelo antes de pegar el bloque: "
            "Claude Desktop no arranca con el PATH de tu terminal, y un 'nz-mcp' a secas no le "
            "funciona."
        ),
        "en": (
            "The executable path could not be determined, so 'command' carries a placeholder. "
            "Get the path with '{command}' and replace it before pasting the block: Claude "
            "Desktop does not start with your terminal PATH, and a bare 'nz-mcp' will not work "
            "for it."
        ),
    },
    "CLI.PROBE_SUGGESTION": {
        "es": (
            "Opcional, solo si algo se comporta raro: 'nz-mcp probe-catalog --profile {profile}' "
            "ejecuta todas las consultas del catálogo (lento y verboso; no hace falta para "
            "empezar)."
        ),
        "en": (
            "Optional, only if something behaves oddly: 'nz-mcp probe-catalog --profile "
            "{profile}' runs every catalog query (slow and noisy; not needed to get started)."
        ),
    },
    # nz-mcp --help — the first screen of the product (issue #209).
    #
    # Three rules apply to every "CLI.HELP.*" value and are enforced by
    # tests/unit/test_cli_help.py, because this is the one screen read by someone who has
    # no context at all:
    #
    # 1. What the command is *for*, not how it works. No MCP tool names, no file names, no
    #    reStructuredText markup: whoever reads the help has not read the code.
    # 2. Encodable in the legacy Windows console code pages (cp437 / cp850). Lowercase
    #    accented letters, "ñ" and "¿" are fine there; em dashes, ellipsis characters,
    #    arrows and *uppercase* accented vowels are not, and the console renders them
    #    as "?" — which is what the CLI design walk found on the "doctor" line.
    # 3. One sentence where one sentence does. The list is read top to bottom by someone
    #    deciding what to type next.
    "CLI.HELP.APP": {
        "es": (
            "Servidor MCP para IBM Netezza: conecta tu asistente de IA a tus bases de datos.\n\n"
            "Si acabas de instalarlo, empieza por: nz-mcp init"
        ),
        "en": (
            "MCP server for IBM Netezza: connects your AI assistant to your databases.\n\n"
            "If you just installed it, start with: nz-mcp init"
        ),
    },
    "CLI.HELP.COMMANDS_PANEL": {
        "es": "Comandos (en el orden en que se usan)",
        "en": "Commands (in the order you use them)",
    },
    "CLI.HELP.INIT": {
        "es": "Crea tu primer perfil de conexión, paso a paso. Empieza por aquí.",
        "en": "Create your first connection profile, step by step. Start here.",
    },
    "CLI.HELP.TEST_CONNECTION": {
        "es": "Comprueba que el perfil activo llega a Netezza, y dice qué mirar si no llega.",
        "en": "Check that the active profile reaches Netezza, and say what to look at if not.",
    },
    "CLI.HELP.LIST_PROFILES": {
        "es": "Muestra los perfiles y a qué host y base de datos apunta cada uno.",
        "en": "Show the configured profiles and which host and database each one points to.",
    },
    "CLI.HELP.SWITCH_PROFILE": {
        "es": "Elige el perfil que usarán los próximos comandos y el servidor.",
        "en": "Pick the profile the next commands and the server will use.",
    },
    "CLI.HELP.ADD_PROFILE": {
        "es": "Añade otro perfil, por ejemplo para un segundo entorno.",
        "en": "Add another profile, for example for a second environment.",
    },
    "CLI.HELP.EDIT_PROFILE": {
        "es": "Cambia campos sueltos de un perfil sin repetir el asistente entero.",
        "en": "Change single fields of a profile without going through the whole wizard.",
    },
    "CLI.HELP.REMOVE_PROFILE": {
        "es": "Borra un perfil y su password del gestor de credenciales del sistema.",
        "en": "Delete a profile and its password from your OS credential manager.",
    },
    "CLI.HELP.DOCTOR": {
        "es": "Revisa la instalación sin tocar Netezza: versión, perfiles y credenciales.",
        "en": "Check the install without connecting to Netezza: version, profiles, credentials.",
    },
    "CLI.HELP.PROBE_CATALOG": {
        "es": "Ejecuta contra Netezza todas las consultas de catálogo y dice cuáles fallan.",
        "en": "Run every catalog query against Netezza and report which ones fail.",
    },
    "CLI.HELP.TOOLS": {
        "es": "Lista las herramientas que el servidor ofrece al asistente, con lo que hace cada una.",
        "en": "List the tools the server offers the assistant, with what each one does.",
    },
    "CLI.HELP.VERSION": {
        "es": "Muestra la versión instalada.",
        "en": "Print the installed version.",
    },
    "CLI.HELP.SERVE": {
        "es": "Arranca el servidor MCP. Lo lanza tu cliente de IA; no hace falta a mano.",
        "en": "Run the MCP server. Your AI client starts it; you do not need to run it by hand.",
    },
    "CLI.HELP.HELP": {
        "es": "Muestra las tareas del menú y el comando que ejecuta cada una.",
        "en": "Show the menu's tasks and the command each one runs.",
    },
    # Options and arguments of those commands.
    "CLI.HELP.OPT.NEW_PROFILE_NAME": {
        "es": "Nombre del perfil nuevo",
        "en": "Name of the new profile",
    },
    "CLI.HELP.OPT.EXISTING_PROFILE_NAME": {
        "es": "Nombre de un perfil ya configurado",
        "en": "Name of a profile that already exists",
    },
    "CLI.HELP.OPT.PROFILE_TO_DELETE": {
        "es": "Nombre del perfil que se borra",
        "en": "Name of the profile to delete",
    },
    "CLI.HELP.OPT.SET_ACTIVE": {
        "es": "Deja el perfil nuevo como activo si todavía no hay ninguno",
        "en": "Make the new profile the active one when there is none yet",
    },
    "CLI.HELP.OPT.PROFILE": {
        "es": "Perfil a usar (por defecto, el activo)",
        "en": "Profile to use (defaults to the active one)",
    },
    "CLI.HELP.OPT.JSON": {
        "es": "Imprime el resultado como JSON, para leerlo desde un script",
        "en": "Print the result as JSON, to read it from a script",
    },
    "CLI.HELP.OPT.NAME_FILTER": {
        "es": "Muestra solo las herramientas cuyo nombre contenga este texto",
        "en": "Show only the tools whose name contains this text",
    },
    "CLI.HELP.OPT.MODE": {
        "es": "Permiso del perfil: read, write o admin",
        "en": "Profile permission: read, write or admin",
    },
    "CLI.HELP.OPT.DATABASE": {
        "es": "Base de datos por defecto del perfil",
        "en": "Default database of the profile",
    },
    "CLI.HELP.OPT.MAX_ROWS_DEFAULT": {
        "es": "Filas que devuelve una consulta cuando nadie pide otro límite",
        "en": "Rows a query returns when nothing else is asked for",
    },
    "CLI.HELP.OPT.TIMEOUT_S_DEFAULT": {
        "es": "Segundos que se espera a una consulta antes de cortarla",
        "en": "Seconds a query is given before it is cut off",
    },
    "CLI.HELP.OPT.YES": {
        "es": "Responde 'sí' a cada confirmación sin preguntar (para scripts y CI)",
        "en": "Answer 'yes' to every confirmation without asking (for scripts and CI)",
    },
    # nz-mcp list-profiles — where each profile points, and which one is in use.
    "CLI.PROFILES_EMPTY": {
        "es": "No hay ningún perfil configurado todavía. Crea el primero con: nz-mcp init",
        "en": "No profile is configured yet. Create the first one with: nz-mcp init",
    },
    "CLI.PROFILES_COLUMN_NAME": {
        "es": "Perfil",
        "en": "Profile",
    },
    "CLI.PROFILES_COLUMN_HOST": {
        "es": "Host",
        "en": "Host",
    },
    "CLI.PROFILES_COLUMN_DATABASE": {
        "es": "Base de datos",
        "en": "Database",
    },
    "CLI.PROFILES_COLUMN_MODE": {
        "es": "Modo",
        "en": "Mode",
    },
    # The marker is text, not colour: the header names the column and the cell carries an
    # asterisk, so nothing is lost by whoever redirects the output or does not see colour.
    "CLI.PROFILES_COLUMN_ACTIVE": {
        "es": "Activo",
        "en": "Active",
    },
    "CLI.PROFILES_NEXT_STEP": {
        "es": "Cambia el activo con: nz-mcp switch-profile <perfil>",
        "en": "Change the active one with: nz-mcp switch-profile <profile>",
    },
    "CLI.PROFILES_SINGLE_NEXT_STEP": {
        "es": "Comprueba que llega con: nz-mcp test-connection",
        "en": "Check that it connects with: nz-mcp test-connection",
    },
    # nz-mcp tools — the catalog the server exposes, read from the live registry.
    "CLI.TOOLS_COLUMN_TOOL": {
        "es": "Herramienta",
        "en": "Tool",
    },
    "CLI.TOOLS_COLUMN_MODE": {
        "es": "Modo",
        "en": "Mode",
    },
    "CLI.TOOLS_COLUMN_DESCRIPTION": {
        "es": "Qué hace",
        "en": "What it does",
    },
    "CLI.TOOLS_COUNT": {
        "es": "{n} de {total} herramientas.",
        "en": "{n} of {total} tools.",
    },
    "CLI.TOOLS_NONE": {
        "es": "Ninguna herramienta coincide con '{name}'.",
        "en": "No tool matches '{name}'.",
    },
    "CLI.TOOLS_NEXT_STEP": {
        "es": "El detalle de cada herramienta está en docs/architecture/tools-contract.md",
        "en": "Each tool's detail is in docs/architecture/tools-contract.md",
    },
    # nz-mcp edit-profile
    "CLI.EDIT_PROFILE_INVALID_MODE": {
        "es": (
            "'{value}' no es un modo válido. Usa read (solo consultas), write (además "
            "INSERT, UPDATE y DELETE) o admin (además DDL)."
        ),
        "en": (
            "'{value}' is not a valid mode. Use read (queries only), write (also INSERT, "
            "UPDATE and DELETE) or admin (also DDL)."
        ),
    },
    "CLI.EDIT_PROFILE_NO_CHANGES": {
        "es": (
            "No se ha cambiado nada: indica al menos uno de --mode, --database, "
            "--max-rows-default o --timeout-s-default."
        ),
        "en": (
            "Nothing changed: pass at least one of --mode, --database, --max-rows-default "
            "or --timeout-s-default."
        ),
    },
    "CLI.EDIT_PROFILE_UPDATED": {
        "es": "Perfil '{profile}' actualizado (modo {mode}).",
        "en": "Profile '{profile}' updated (mode {mode}).",
    },
    # nz-mcp test-connection — the prefixes used to be English while the hint next to them
    # was translated, which left a single screen speaking two languages.
    "CLI.TEST_CONNECTION_OK": {
        "es": "OK: conectado a {detail} como {user}.",
        "en": "OK: connected to {detail} as {user}.",
    },
    "CLI.TEST_CONNECTION_FAIL": {
        "es": "FALLA: {detail}",
        "en": "FAIL: {detail}",
    },
    "CLI.TEST_CONNECTION_HINT": {
        "es": "Qué mirar: {hint}",
        "en": "What to look at: {hint}",
    },
    # nz-mcp doctor (CLI diagnostics — no secrets)
    "DOCTOR.HEADER": {
        "es": "Diagnóstico local (nz-mcp doctor)",
        "en": "Local diagnostics (nz-mcp doctor)",
    },
    "DOCTOR.BOOL_YES": {
        "es": "sí",
        "en": "yes",
    },
    "DOCTOR.BOOL_NO": {
        "es": "no",
        "en": "no",
    },
    "DOCTOR.NONE": {
        "es": "(ninguno)",
        "en": "(none)",
    },
    "DOCTOR.LABEL.NZ_MCP_VERSION": {
        "es": "Versión nz-mcp",
        "en": "nz-mcp version",
    },
    "DOCTOR.LABEL.PYTHON_VERSION": {
        "es": "Versión de Python",
        "en": "Python version",
    },
    "DOCTOR.LABEL.PLATFORM": {
        "es": "Plataforma",
        "en": "Platform",
    },
    "DOCTOR.LABEL.CONFIG_DIR": {
        "es": "Directorio de configuración",
        "en": "Configuration directory",
    },
    "DOCTOR.LABEL.EXISTS": {
        "es": "Existe",
        "en": "Exists",
    },
    "DOCTOR.LABEL.WRITABLE": {
        "es": "Escribible",
        "en": "Writable",
    },
    "DOCTOR.LABEL.PROFILES_PATH": {
        "es": "Ruta de perfiles",
        "en": "Profiles path",
    },
    "DOCTOR.LABEL.PROFILES_LOAD_OK": {
        "es": "Carga de perfiles OK",
        "en": "Profiles load OK",
    },
    "DOCTOR.LABEL.PROFILES_COUNT": {
        "es": "Número de perfiles",
        "en": "Profile count",
    },
    "DOCTOR.LABEL.PROFILES_NAMES": {
        "es": "Nombres de perfiles",
        "en": "Profile names",
    },
    "DOCTOR.LABEL.ACTIVE_PROFILE": {
        "es": "Perfil activo",
        "en": "Active profile",
    },
    "DOCTOR.LABEL.TERMINAL_LEVEL": {
        "es": "Nivel del terminal",
        "en": "Terminal level",
    },
    "DOCTOR.LABEL.TERMINAL_DRAWS": {
        "es": "Dibuja",
        "en": "Draws",
    },
    "DOCTOR.TERMINAL.LEVEL_0": {
        "es": "ASCII sin color (el piso garantizado)",
        "en": "ASCII without colour (the guaranteed floor)",
    },
    "DOCTOR.TERMINAL.LEVEL_1": {
        "es": "color, bordes redondeados e indicador fluido",
        "en": "colour, rounded borders and a fluid indicator",
    },
    "DOCTOR.LABEL.KEYRING_BACKEND": {
        "es": "Backend de keyring",
        "en": "Keyring backend",
    },
    "DOCTOR.LABEL.AVAILABLE": {
        "es": "Disponible",
        "en": "Available",
    },
    "DOCTOR.LABEL.LOCALE": {
        "es": "Idioma (locale)",
        "en": "Locale",
    },
    "DOCTOR.CRITICAL_HEADER": {
        "es": "Problemas críticos detectados:",
        "en": "Critical issues detected:",
    },
    "DOCTOR.CRITICAL.CONFIG_DIR_NOT_WRITABLE": {
        "es": "El directorio de configuración no es escribible.",
        "en": "The configuration directory is not writable.",
    },
    "DOCTOR.CRITICAL.KEYRING_UNAVAILABLE": {
        "es": "El backend de keyring no está disponible. {hint}",
        "en": "The keyring backend is unavailable. {hint}",
    },
    # probe-catalog CLI
    "PROBE_CATALOG.HEADER": {
        "es": "Diagnóstico de catálogo — perfil: {profile}",
        "en": "Catalog probe — profile: {profile}",
    },
    "PROBE_CATALOG.CONFIG_ERROR": {
        "es": "No se pudo ejecutar el probe de catálogo: {detail}",
        "en": "Cannot run catalog probe: {detail}",
    },
    "PROBE_CATALOG.LINE_OK": {
        "es": "[OK] {query_id} — {ms:.1f} ms, {rows} filas",
        "en": "[OK] {query_id} — {ms:.1f} ms, {rows} rows",
    },
    "PROBE_CATALOG.LINE_FAIL": {
        "es": "[FAIL] {query_id}: {detail}",
        "en": "[FAIL] {query_id}: {detail}",
    },
    "PROBE_CATALOG.LINE_WARN": {
        "es": "[WARN] {query_id} — no validado (falta objeto real): {detail}",
        "en": "[WARN] {query_id} — not validated (needs real object): {detail}",
    },
    # What the transient indicator says while a query is in flight. It names the query, which
    # is what tells someone where a run got stuck; the counter is honest because ALL_QUERIES
    # knows the total.
    "PROBE_CATALOG.RUNNING": {
        "es": "consultando {query_id}",
        "en": "running {query_id}",
    },
    # Closing lines. The report says what happened in one sentence, after the failures and
    # before the next step, so nothing actionable is buried among the successes.
    "PROBE_CATALOG.SUMMARY_ALL_OK": {
        "es": "Las {total} consultas del catálogo responden.",
        "en": "All {total} catalog queries answer.",
    },
    "PROBE_CATALOG.SUMMARY": {
        "es": "{ok} de {total} consultas OK: {failed} con fallo, {warned} sin validar.",
        "en": "{ok} of {total} queries OK: {failed} failed, {warned} not validated.",
    },
    "PROBE_CATALOG.NEXT_STEP_OK": {
        "es": (
            "Si algo sigue comportándose raro, no es el catálogo: mira 'nz-mcp doctor'. "
            "Para ver las {total} consultas una a una: nz-mcp probe-catalog --verbose"
        ),
        "en": (
            "If something still behaves oddly, it is not the catalog: try 'nz-mcp doctor'. "
            "To see the {total} queries one by one: nz-mcp probe-catalog --verbose"
        ),
    },
    "PROBE_CATALOG.NEXT_STEP_FAILED": {
        "es": (
            "Cada fallo señala una consulta del catálogo. Si has puesto un override, revisa "
            "catalog_overrides.<consulta> en tu perfil de profiles.toml, o borra esa entrada "
            "para volver a la consulta integrada."
        ),
        "en": (
            "Each failure points at one catalog query. If you set an override, review "
            "catalog_overrides.<query> in your profile in profiles.toml, or delete that entry "
            "to fall back to the built-in query."
        ),
    },
    # Columns of --verbose. The status markers stay ASCII and untranslated: they are the same
    # OK / WARN / FAIL the rest of the CLI and the README already use.
    "PROBE_CATALOG.COLUMN_QUERY": {
        "es": "Consulta",
        "en": "Query",
    },
    "PROBE_CATALOG.COLUMN_STATUS": {
        "es": "Estado",
        "en": "Status",
    },
    "PROBE_CATALOG.COLUMN_MS": {
        "es": "ms",
        "en": "ms",
    },
    "PROBE_CATALOG.COLUMN_ROWS": {
        "es": "Filas",
        "en": "Rows",
    },
    # nz_compare_rows
    "COMPARE_ROWS.HINT.SAMPLE_CAPPED": {
        "es": (
            "Muestras limitadas a {limit} claves por lado; quedan {missing_a} de A y "
            "{missing_b} de B. Sube el parámetro 'limit' (máx {cap}) para ver más."
        ),
        "en": (
            "Samples capped at {limit} keys per side; {missing_a} from A and "
            "{missing_b} from B left out. Raise the 'limit' parameter (max {cap}) to see more."
        ),
    },
    # update-notify (issue #349): one line, on stderr, when PyPI has a newer release.
    "CLI.UPDATE_AVAILABLE": {
        "es": (
            "Hay una versión nueva de nz-mcp: {latest} (tienes {installed}). Actualiza con "
            "'{command}'."
        ),
        "en": (
            "A new nz-mcp version is available: {latest} (you have {installed}). Upgrade with "
            "'{command}'."
        ),
    },
}


def resolve_locale(explicit: Locale | None = None) -> Locale:
    """Resolve locale: explicit > NZ_MCP_LANG env > LANG env > default."""
    if explicit in ("es", "en"):
        return explicit
    for env in ("NZ_MCP_LANG", "LANG"):
        value = os.environ.get(env, "").lower()
        if value.startswith("es"):
            return "es"
        if value.startswith("en"):
            return "en"
    try:
        loc = _std_locale.getdefaultlocale()[0]
        if loc and str(loc).lower().startswith("es"):
            return "es"
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return DEFAULT_LOCALE


def t(key: str, locale: Locale | None = None, **fmt: object) -> str:
    """Translate ``key`` to the target locale, formatting with ``fmt`` if needed.

    Raises ``KeyError`` if the key is unknown — fail loud, not silent.
    """
    msg = MESSAGES[key]
    loc = resolve_locale(locale)
    text = msg[loc]
    return text.format(**fmt) if fmt else text


def both(key: str, **fmt: object) -> dict[str, str]:
    """Return ``{"es": ..., "en": ...}`` rendered with ``fmt``."""
    msg = MESSAGES[key]
    return {
        "es": msg["es"].format(**fmt) if fmt else msg["es"],
        "en": msg["en"].format(**fmt) if fmt else msg["en"],
    }
