# Datos de los planes

Cómo se guarda la información de los planes de salud para que el bot responda preciso.

## Archivos

| Archivo | Qué tiene | Quién lo llena |
|---|---|---|
| `planes/<codigo>.json` | Un plan completo: redes, coberturas, urgencias, CAEC, farmacia, tiempos de espera | Datos públicos de la Superintendencia + PDF del plan |
| `prestadores.json` | Cada clínica una sola vez: nombre, otros nombres, dirección, comuna | Se escribe una vez, sirve para todos los planes |
| `../app/modelo_plan.py` | Las reglas del formato: qué campos existen y qué valores aceptan | Código; se cambia solo si cambia la estructura |

| `precios/integramedica.csv` | Precios particulares 2026 de Integramédica (26 sedes RM): un precio general por prestación y las sedes con precio distinto | Aranceles en PDF de integramedica.cl/aranceles-medicos, leídos con `pdftotext -raw` |

## Reglas

1. **Todo monto lleva unidad y alcance.** `{"valor": 0.95, "unidad": "UF", "alcance": "por_prestacion"}`. Nunca un número suelto.
2. **Las clínicas van por id.** Un plan dice `"indisa-maipu"`, no "Clínica Indisa Maipú". La dirección vive en `prestadores.json`.
3. **Lo que no se sabe queda vacío** (`null`). No se inventa ni se copia de otro plan.
4. **Cobertura de cada prestación en dos modalidades:** `preferente` (en la red) y `libre_eleccion` (fuera de la red).
   - `incluido`: entra en el % de la red, sin tope propio.
   - `porcentaje`: cubre `pct`, con sus topes.
   - `no_aplica`: esa modalidad no la cubre.

## De dónde sale cada parte

| Parte del plan | Fuente |
|---|---|
| Identificación, arancel, tope anual | Datos públicos: archivo "Planes de Salud" |
| % y topes de libre elección por prestación | Datos públicos: archivo "Cobertura Planes" |
| Valor en pesos del AC4 por prestación | Datos públicos: archivo "Arancel Isapre" (Consalud = 107, AC4 = arancel 394) |
| Red preferente, urgencias, CAEC, farmacia, restringidas, tiempos de espera | PDF del plan |

Datos públicos: https://www.superdesalud.gob.cl/tax-biblioteca-digital/datos-abiertos-de-isapres-6988/

## Revisión automática

El modelo revisa cada plan antes de guardarlo:
- que cada campo tenga el tipo correcto,
- que cada clínica nombrada exista en `prestadores.json`,
- y avisa lo que falta (por ejemplo, porcentajes de libre elección que el PDF no trae).

## Pendiente

- Generar la ficha ordenada que recibe el bot a partir del JSON.
- Cargar los % de libre elección y los valores en pesos desde los datos públicos.
- Completar direcciones en `prestadores.json`.
