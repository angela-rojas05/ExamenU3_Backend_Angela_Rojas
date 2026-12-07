# Auditoría del dashboard financiero

Proyecto del examen práctico del tercer parcial. Este registro comenzó antes de modificar la implementación del proyecto base.

## Diagnóstico inicial (TODO 0)

Ejecuté `python -m pytest -q` con Python 3.12.10 y las dependencias de `requirements.txt`: **4 pruebas pasaron, 8 fallaron y 3 quedaron omitidas**. Después reproduje la carrera de peticiones en el navegador.

| Síntoma reproducido | Evidencia inicial | Hipótesis inicial |
| --- | --- | --- |
| Se puede leer una cuenta de otra empresa o una cuenta inactiva. | Las pruebas `test_foreign_account_is_not_visible` y `test_inactive_account_is_not_available` fallaron; la consulta de Empresa A devolvió los saldos `5000.00` y `7500.00` de la cuenta privada B. | La validación de cuenta comprueba existencia, pero no empresa ni estado activo. |
| El saldo y los días de la serie son incorrectos. | Banco del 1 al 7 de noviembre devolvió saldo inicial `1000.00`, final `11249.00` y solo cuatro puntos; cuatro pruebas financieras fallaron. | No se consideran movimientos previos, se incluye uno inactivo y se recorren solo días con movimientos. |
| Repetir una operación crea otra fila. | La misma llave devolvió `tx-100` y `tx-101`; dos pruebas de idempotencia fallaron. | El almacén inserta sin buscar una llave ya utilizada. |
| Una respuesta lenta reemplaza a la más reciente. | En el navegador, pedí 1–7 de noviembre con 1.2 s de retraso y enseguida 4–7 sin retraso. Se mostró 4–7 y después regresó a 1–7. | El cliente aplica cada respuesta sin comprobar si pertenece a la última solicitud. |

Orden de trabajo: aislamiento entre empresas, serie financiera, idempotencia, respuestas fuera de orden, pruebas propias y documentación final. Las hipótesis se revisarán al corregir cada punto.
