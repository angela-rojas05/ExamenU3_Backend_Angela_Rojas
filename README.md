# Auditoría del dashboard financiero

Proyecto del examen práctico del tercer parcial. Este registro comenzó antes de modificar la implementación del proyecto base.

## Ejecución

Se necesita **Python 3.10 o superior** y Git. La solución se verificó con Python **3.12.10**. No requiere base de datos, variables de ambiente, Node.js ni servicios externos. Desde una terminal:

```bash
git clone https://github.com/angela-rojas05/ExamenU3_Backend_Angela_Rojas.git
cd ExamenU3_Backend_Angela_Rojas
python -m venv .venv
```

En **PowerShell**, activa el entorno e instala las dependencias:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest
python -m uvicorn app.main:app --reload
```

Si PowerShell impide la activación, los mismos comandos se pueden ejecutar con `.\.venv\Scripts\python` en lugar de `python`; por ejemplo, `.\.venv\Scripts\python -m pip install -r requirements.txt`.

En **macOS o Linux**:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest
python -m uvicorn app.main:app --reload
```

Abre el dashboard en <http://127.0.0.1:8000/> y GraphiQL en <http://127.0.0.1:8000/graphql>. Si el puerto está ocupado, agrega `--port 8001` al comando de Uvicorn y abre esa URL. En GraphiQL, el panel **Headers** acepta `{"Authorization": "Bearer admin-empresa-a"}`; `operaciones.graphql` contiene consultas de ejemplo.

Las sesiones **de demostración** disponibles son `admin-empresa-a` (lectura y escritura en A), `consulta-empresa-a` (solo lectura en A), `admin-empresa-b` (lectura y escritura en B) y `sin-lectura-empresa-a` (sin permisos financieros). Son identificadores del proyecto de examen, no credenciales reales. La empresa se obtiene de la sesión, no de un selector libre.

El resultado esperado de `python -m pytest` es **15 pruebas correctas, 0 fallidas y 0 omitidas**. Los datos están en memoria: las pruebas reinician el almacén antes de cada caso, mientras que el servidor conserva las operaciones del dashboard hasta reiniciarlo. El botón **Ejecutar doble envío** agrega un único movimiento de prueba al saldo de la sesión actual.

## Diagnóstico inicial (TODO 0)

Ejecuté `python -m pytest -q` con Python 3.12.10 y las dependencias de `requirements.txt`: **4 pruebas pasaron, 8 fallaron y 3 quedaron omitidas**. Después reproduje la carrera de peticiones en el navegador.

| Síntoma reproducido | Evidencia inicial | Hipótesis inicial |
| --- | --- | --- |
| Se puede leer una cuenta de otra empresa o una cuenta inactiva. | Las pruebas `test_foreign_account_is_not_visible` y `test_inactive_account_is_not_available` fallaron; la consulta de Empresa A devolvió los saldos `5000.00` y `7500.00` de la cuenta privada B. | La validación de cuenta comprueba existencia, pero no empresa ni estado activo. |
| El saldo y los días de la serie son incorrectos. | Banco del 1 al 7 de noviembre devolvió saldo inicial `1000.00`, final `11249.00` y solo cuatro puntos; cuatro pruebas financieras fallaron. | No se consideran movimientos previos, se incluye uno inactivo y se recorren solo días con movimientos. |
| Repetir una operación crea otra fila. | La misma llave devolvió `tx-100` y `tx-101`; dos pruebas de idempotencia fallaron. | El almacén inserta sin buscar una llave ya utilizada. |
| Una respuesta lenta reemplaza a la más reciente. | En el navegador, pedí 1–7 de noviembre con 1.2 s de retraso y enseguida 4–7 sin retraso. Se mostró 4–7 y después regresó a 1–7. | El cliente aplica cada respuesta sin comprobar si pertenece a la última solicitud. |

Orden de trabajo: aislamiento entre empresas, serie financiera, idempotencia, respuestas fuera de orden, pruebas propias y documentación final. Las hipótesis se revisarán al corregir cada punto.

## Diagnóstico y decisiones

### TODO 0 — Medir antes de corregir

**Síntoma y causa:** la línea base tenía ocho fallas y tres pruebas omitidas; los TODO del código señalaban reglas sin implementar. **Solución:** ejecutar `pytest`, consultar el dashboard y registrar las observaciones y el orden de trabajo antes de editar el código. **Alternativa descartada:** cambiar los valores esperados de las pruebas para obtener una ejecución verde, porque habría ocultado los defectos. **Evidencia:** la tabla de diagnóstico inicial y el primer commit conservan ese registro.

### TODO 1 — Aislamiento entre empresas

**Síntoma y causa:** Empresa A podía leer saldos de la cuenta privada B y consultar una cuenta inactiva. `get_account_for_session` solo comprobaba que la cuenta existiera. **Solución:** comprobar el permiso `accounts.read`, la existencia, el estado activo y la coincidencia con la empresa de la sesión en el mismo servicio que usan consultas y mutaciones. Las cuentas inexistentes, inactivas o ajenas producen exactamente `Cuenta no disponible`, sin datos de la cuenta; una sesión sin permiso produce `Permiso insuficiente` y un token ausente o inválido produce `No autorizado`.

**Alternativa descartada:** ocultar cuentas solo en el selector del dashboard; una llamada directa a GraphQL habría seguido accediendo a ellas. **Evidencia:** las pruebas visibles de cuentas ajenas e inactivas pasan, y `test_foreign_company_cannot_create_a_transaction` comprueba que la mutación tampoco crea una fila ajena.

### TODO 2 — Serie financiera

**Síntoma y causa:** Banco del 1 al 7 de noviembre comenzaba en `1000.00`, terminaba en `11249.00` y omitía días. El cálculo ignoraba el movimiento anterior al período, sumaba uno inactivo y recorría solo fechas con movimientos. **Solución:** sumar al saldo base los movimientos activos anteriores a `fromDate`, excluir todos los inactivos y recorrer cada fecha desde `fromDate` hasta `toDate`, ambas incluidas. Cada punto calcula ingresos, egresos, `net` y saldo con `Decimal`.

**Alternativa descartada:** completar solo los días presentes en `by_day`; seguirían faltando días sin movimientos y cuentas sin actividad. **Evidencia:** pasan las cuatro pruebas financieras visibles y la prueba propia de un período de un solo día confirma que el movimiento en `fromDate` pertenece al punto de ese día, no al saldo inicial.

### TODO 3 — Idempotencia

**Síntoma y causa:** dos envíos con la misma llave creaban `tx-100` y `tx-101`; el almacén siempre insertaba. **Solución:** dentro del mismo `with self._lock`, buscar una llave ya usada. Si cuenta, fecha, tipo e importe `Decimal` coinciden, devolver la transacción original; si difieren, lanzar `ValidationError` con la frase `otros datos`. Elegí que la llave sea **única en todo el almacén**. Una llave nueva permite otro movimiento aunque los datos sean iguales.

**Alternativa descartada:** comparar el importe como texto, porque `25.0` y `25.00` son el mismo importe; también se descartó `ValueError`, cuyo detalle GraphQL oculta. **Evidencia:** pasan las dos pruebas visibles y la prueba propia compara formatos de importe y llaves distintas. El dashboard devuelve `tx-100` en ambos envíos de la misma operación.

### TODO 4 — Respuestas fuera de orden

**Síntoma y causa:** una consulta lenta de 1–7 de noviembre reemplazaba la vista ya actualizada a 4–7. El cliente pintaba cada respuesta sin comprobar su vigencia. **Solución:** asignar un número creciente a cada solicitud de serie y aplicar solo la respuesta del número más reciente. Al cambiar la sesión se invalida la solicitud anterior. También se descartan resultados obsoletos de carga de cuentas y errores de serie anteriores, para que no borren el resultado nuevo. `delayMs` se conserva para reproducir el caso.

**Alternativa descartada:** `AbortController` habría requerido propagar una señal y manejar la cancelación en `graphql`; el contador resuelve el orden aun si el servidor termina una petición anterior. Esa petición anterior **sí termina**, pero su resultado o error se ignora en la interfaz. **Evidencia:** en el navegador, lancé 1–7 con 1.2 segundos de retraso y enseguida 4–7 sin retraso. La pantalla quedó en 4–7 tras ambas respuestas. Repetí la secuencia con una petición anterior inválida y el error viejo no borró la vista válida.

### TODO 5 — Pruebas propias

**Síntoma y causa:** `tests/test_student.py` tenía tres casos omitidos, por lo que no cubría condiciones adicionales. **Solución:** reemplazarlos por pruebas ejecutables que verifican (1) inclusión del movimiento en el primer día de un período de un solo día, (2) rechazo de una mutación entre empresas sin insertar una fila y (3) reintento con importe normalizado frente a una llave diferente.

**Alternativa descartada:** copiar los casos visibles o quitar sus omisiones sin aserciones; no aportaría cobertura real. **Evidencia:** `python -m pytest` completa 15 pruebas sin fallas ni omisiones.

### TODO 6 — Documentación de la entrega

**Síntoma y causa:** el proyecto base no tenía instrucciones de ejecución propias ni un registro de decisiones del estudiante. **Solución:** este README conserva el diagnóstico inicial, comandos reproducibles, evidencia, resultados, arquitectura propuesta y uso de IA. **Alternativa descartada:** remitir solo a las instrucciones del examen; no explica las decisiones ni los pasos de esta entrega. **Evidencia:** los comandos de este documento se ejecutaron desde la raíz del repositorio.

## Resultados comprobados

| Comprobación | Resultado |
| --- | --- |
| Línea base antes de corregir | 4 correctas, 8 fallidas, 3 omitidas |
| Ejecución final de `python -m pytest -q` | 15 correctas, 0 fallidas, 0 omitidas |
| Banco, 2026-11-01 a 2026-11-07 | Saldo inicial `1200.00`, saldo final `1450.00`, siete puntos |
| Día 2026-11-03 | Ingresos `0.00`, egresos `0.00`, `net` `0.00`, saldo `1400.00`; el movimiento inactivo de ese día se excluye |
| Doble envío con la misma llave tras reiniciar el servidor | `firstId = tx-100`, `secondId = tx-100`; una sola fila nueva |

Un aviso de deprecación de Starlette/HTTPX puede aparecer con las versiones de dependencias instaladas y no afecta el resultado de las pruebas.

## Decisión arquitectónica: aviso de saldo negativo

Usaría una **cola de eventos para el trabajo interno** y **SSE para avisar al navegador**. Al registrar un movimiento en una implementación persistente, la operación y un evento de salida (*outbox*) se guardarían en una misma transacción de base de datos. Un trabajador consumiría el evento, calcularía el saldo y detectaría la **transición** de saldo no negativo a negativo. Publicaría un aviso con identificador único, cuenta, empresa y saldo. El servidor entregaría al navegador de esa empresa solo sus avisos por SSE, con autorización en la conexión. SSE basta porque el navegador solo necesita recibir eventos; usaría WebSocket si después se requiriera comunicación bidireccional.

La cola y la publicación/suscripción coordinan procesos **dentro** del sistema; SSE es el **transporte hacia el navegador**. Un navegador desconectado no debe ser la única copia del aviso: el evento quedaría persistido y, al reconectar, el cliente solicitaría desde el último identificador recibido (`Last-Event-ID`) o recargaría el estado actual de la cuenta. Polling periódico puede servir como respaldo si SSE no está disponible.

Para evitar efectos repetidos, el mismo `idempotencyKey` no generaría otro movimiento ni otro evento de salida. El consumidor guardaría los identificadores de evento procesados y aplicaría el cambio de estado o aviso una sola vez, incluso si la cola reentrega el mensaje. Esta arquitectura es una propuesta; el examen solo implementa el almacén en memoria y no exige crear la cola ni SSE.

## Uso responsable de IA

Utilicé IA para analizar el código y las fallas iniciales, proponer las correcciones, redactar las tres pruebas adicionales y estructurar este README. La primera versión del control de respuestas solo numeraba las consultas de serie; la amplié para invalidar solicitudes al cambiar sesión y para ignorar cargas de cuentas obsoletas. Comprobé la solución con las pruebas visibles y propias, `node --check dashboard/app.js`, `git diff --check` y las secuencias de retraso y doble envío en el navegador. Verifiqué los saldos y las reglas contra `INSTRUCCIONES_EXAMEN.md`, sin cambiar las expectativas de `tests/test_visible.py`.
