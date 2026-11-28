G360 - Stock Color Consolidator
===============================
Versión Portable 1.2.0

APLICACIÓN: Stock Color Consolidator - CIPSA
Función: Consolidación de stock de colores desde el ERP de CIPSA y exportación a XLSX/HTML.

------------------------------------------------------------
ÍNDICE
------------------------------------------------------------
1. Requisitos del sistema
2. Instalación paso a paso (primera vez)
3. Uso diario
4. Solución de problemas comunes
5. Variables de entorno (opcionales)
6. Notas sobre internet

------------------------------------------------------------
1. REQUERIMOS DEL SISTEMA
------------------------------------------------------------
- Sistema operativo: Windows 10 o superior
- Espacio en disco: mínimo 200 MB libres
- Python 3.12 (incluido en el paquete portable)
- Navegador web (solo para la primera descarga Source 2)
- Conexión a internet (solo la primera vez que se usa la app)

------------------------------------------------------------
2. INSTALACIÓN PASO A PASO (primera vez)
------------------------------------------------------------
Paso 1: Descomprima esta carpeta en la ubicación deseada.
  - Ejemplos: Escritorio, USB, carpeta de documentos.
  - La carpeta debe contener: run.py, launch.bat, launch.vbs, install.bat,
    create_shortcut.vbs, README_PORTABLE.txt, pyproject.toml, uv.lock,
    requirements.txt, .env.example, src/, g360_flet/, assets/

Paso 2: Ejecute "launch.bat" haciendo doble clic.
  - Si es la primera vez, se instalará automáticamente "uv" (gestor Python portable).
  - Se creará un entorno virtual con Python 3.10/3.12.
  - Se instalarán todas las dependencias necesarias (flet, openpyxl, xlrd, pandas,
    beautifulsoup4, lxml, playwright, requests).
  - Se lanzará la aplicación automáticamente al final del proceso.

Paso 3: Primera ejecución de la aplicación
  - Al iniciar, la aplicación verificará si existen credenciales guardadas.
  - Si no hay credenciales, se abrirá un diálogo de login automáticamente.
  - Ingrese su usuario y contraseña del ERP CIPSA (appweb.cipsa.com.pe).
  - Las credenciales se guardarán localmente para futuras ejecuciones.
  - Require conexión a internet solo en este paso para descargar el Source 2.

Paso 4: Uso de la aplicación
  - Una vez logueado, verá el panel principal con pestañas:
    * Source 1: Descarga del stock base desde el ERP.
    * Source 2: Descarga o carga de colores del ERP.
    * Consolidar: Une los datos de Source 1 y Source 2.
    * Exportar: Genera un reporte XLSX o HTML en su escritorio.

------------------------------------------------------------
3. USO DIARIO
------------------------------------------------------------
Al iniciar la aplicación cada día:

1. Verifique su estado de login (icono de candado en esquina superior derecha).
   - Si el candado está cerrado, ya tiene credenciales guardadas.
   - Si el candado está abierto, debe ingresar sus credenciales nuevamente.

2. Descargar Source 1 (stock):
   - Haga clic en el botón "Descargar Source 1".
   - Si ya tiene datos cargados, le preguntará si desea recargar (solo si hubo
     movimientos de stock nuevos).
   - Los datos aparecerán en la tabla principal.

3. Descargar/actualizar Source 2 (colores del ERP):
   - Haga clic en el botón "Descargar Source 2".
   - Si ya tiene datos, le preguntará si desea recargar (solo si hay nuevos colores
     o productos).
   - Se abrirá una ventana del navegador para descargar el archivo desde
     appweb.cipsa.com.pe.
   - Seleccione el archivo descargado y los colores se procesarán automáticamente.

4. Consolidar datos:
   - Los datos de Source 1 y Source 2 se unen automáticamente al momento de
     descargar cada source.
   - Verá la lista de productos con sus stocks, colores, alertas y disponibilidad.

5. Ver detalles de un SKU:
   - Haga clic en cualquier producto de la lista.
   - Se abrirá un modal con los detalles: colores, diseños, alertas de stock.

6. Exportar reporte:
   - Haga clic en el botón "Exportar reporte".
   - Elija formato: XLSX (Excel) u HTML (web).
   - El reporte se guardará automáticamente en su escritorio con nombre:
     "reporte_stock_colores_DDMMAAAA.xlsx" o ".html".
   - El explorador de archivos se abrirá para seleccionar el archivo.

------------------------------------------------------------
4. SOLUCIÓN DE PROBLEMAS COMUNES
------------------------------------------------------------
| Problema | Causa | Solución |
|----------|-------|----------|
| La aplicación no arranca | Python no disponible o corrupto | Reinstale ejecutando launch.bat de nuevo |
| Error "WinError 10013" al conectar | Puerto bloqueado por Windows | Ya está solucionado en run.py con reintento de puertos seguros |
| No se descarga Source 2 | Credenciales incorrectas o sin internet | Verifique usuario/contraseña y conexión a internet |
| El archivo Source 2 no tiene formato esperado | El archivo descargado está corrupto o vacío | Descargue nuevamente desde el ERP |
| No hay datos en el reporte | Falta Source 1 o Source 2 | Cargue ambos sources antes de exportar |
| Error de credenciales en la esquina superior derecha | Contraseña incorrecta o expirada | Use el botón de candado para actualizar credenciales |
| La aplicación se cierra inesperadamente | Memoria insuficiente o archivo muy grande | Cierre otras aplicaciones y intente con un archivo más pequeño |

------------------------------------------------------------
5. VARIABLES DE ENTORNO (opcionales)
------------------------------------------------------------
Las siguientes variables de entorno pueden configurarse. Normalmente se gestionan
dentro de la aplicación, pero pueden definirse manualmente si es necesario:

- G360_S2_URL: URL base del ERP para la descarga Source 2.
  Default: appweb.cipsa.com.pe (se usa automáticamente).
  Solo cambie si accede a una instancia diferente del ERP.

- G360_S2_USER: Usuario para autenticarse en el ERP Source 2.
  Default: se guarda en credenciales locales (APPDATA).
  Si se establece manualmente, sobrescribe el guardado local.

- G360_S2_PASS: Contraseña para autenticarse en el ERP Source 2.
  Default: se guarda en credenciales locales (APPDATA).
  Si se establece manualmente, sobrescribe el guardado local.

Nota: Estas variables también se pueden configurar haciendo clic en el botón
"Candado" (lock icon) en la esquina superior derecha de la aplicación y
ingresando nuevos valores.

------------------------------------------------------------
6. NOTAS SOBRE INTERNET
------------------------------------------------------------
- Primera instalación/primera ejecución: REQUIERE conexión a internet para:
  * Instalar dependencias Python (uv).
  * Descargar el archivo Source 2 desde appweb.cipsa.com.pe.
  * Verificar licencias y credenciales.

- Después de la primera ejecución: La aplicación funciona SIN internet para:
  * Ver stock y colores ya cargados.
  * Generar reportes XLSX/HTML con datos locales.
  * Consultar productos y detalles internos.

- Si cambia de computadora o reinstala: Nuevamente requiere internet para la
  instalación inicial y para ingresar/actualizar credenciales ERP.

- El acceso al ERP es: https://appweb.cipsa.com.pe (puede requerir VPN en
  algunas redes corporativas).

------------------------------------------------------------
CONTACTO / SOPORTE
------------------------------------------------------------
- Desarrollador: G360 Ecosystem
- Proyecto: g360-erp-stock-consolidator
- ERP de referencia: CIPSA (appweb.cipsa.com.pe)
- Dudas o reportes de errores: consultar el archivo run_log.txt en el directorio
  de la aplicación o contactar al equipo de soporte técnico.

- Para actualizar la aplicación: Ejecute launch.bat de nuevo. Si ya tiene una
  versión anterior, se actualizarán solo los archivos cambiados (modo portable,
  los datos personales no se pierden).

------------------------------------------------------------
FIN DEL INSTRUCTIVO
------------------------------------------------------------