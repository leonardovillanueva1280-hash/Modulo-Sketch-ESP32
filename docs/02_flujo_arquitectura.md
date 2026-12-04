# Flujo y arquitectura - Módulo Sketch ESP32

## 1. Flujo principal

**Solicitud de compilación → validación del proyecto ESP-IDF → configuración opcional del objetivo → ejecución de la compilación → identificación de artefactos → generación del resultado JSON.**

El backend ESP-IDF recibe las solicitudes del módulo Sketch, ejecuta las operaciones correspondientes y devuelve resultados estructurados para su consumo por los demás módulos de la IDE.

La integración con Editor, Log/Monitorización y los demás módulos debe respetar el contrato de integración acordado. Aunque ya se realizaron pruebas de comunicación mediante la API de la IDE, la validación completa desde la interfaz gráfica y la integración con Log continúan pendientes.

La carga al ESP32 es una operación independiente de la compilación. La operación `subir` está implementada en el backend, pero su funcionamiento con una placa física continúa pendiente de validación.

**Nota de compatibilidad:** ESP-IDF utiliza proyectos basados en CMake y no compila directamente un archivo `.ino` como un proyecto ESP-IDF convencional. Por ello, el Editor debe trabajar con archivos y estructuras compatibles con ESP-IDF antes de solicitar una compilación.

## 2. Componentes

- **Interfaz Sketch:** permite solicitar operaciones del backend, como la compilación, y debe proporcionar la ruta del proyecto y el objetivo correspondiente.
- **Backend ESP-IDF:** valida el proyecto, prepara el entorno de ejecución, ejecuta las operaciones admitidas y devuelve resultados en formato JSON.
- **Editor/Compilador:** proporciona los archivos del proyecto que se utilizarán durante la compilación y recibe los resultados conforme al contrato de integración.
- **Log/Monitorización:** debe mostrar o registrar los mensajes, advertencias y errores generados durante las operaciones. Su integración conjunta con el backend continúa pendiente de validación.
- **IDE principal:** coordina la configuración y la comunicación entre los módulos.
- **Gestión de artefactos:** identifica los archivos generados por una compilación exitosa y comunica sus ubicaciones para que puedan consultarse o exportarse.

Los componentes representan las responsabilidades previstas dentro de la arquitectura. Su descripción no implica que todas las conexiones entre ellos estén terminadas o validadas.

## 3. Principios de diseño

- Separar el backend de la interfaz gráfica.
- Utilizar ESP-IDF como sistema de compilación, sin depender de Arduino IDE ni Arduino CLI en el flujo actual.
- Validar la existencia del proyecto y de su archivo `CMakeLists.txt`.
- Identificar explícitamente el objetivo de compilación.
- Preparar el entorno de ejecución requerido por ESP-IDF.
- Capturar la salida estándar, los errores y el código de retorno de cada operación.
- Identificar la carpeta de compilación y los artefactos generados.
- No declarar una compilación exitosa si el proceso termina con error.
- No presentar archivos `.bin` antiguos como resultado de una compilación fallida.
- No asumir que todas las placas ESP32 utilizan la misma configuración o generan exactamente los mismos artefactos.
- Mantener la carga física y la monitorización serial como operaciones independientes hasta completar su validación.
- No declarar terminada la integración entre módulos antes de ejecutar y documentar las pruebas correspondientes.

## 4. Estado de validación

- **Entorno ESP-IDF:** versión 6.1 verificada.
- **Proyecto de ejemplo:** compilación de `hello_idf` completada correctamente mediante el backend.
- **Configuración del objetivo `esp32`:** ejecutada correctamente mediante el backend.
- **Manejo de entradas inválidas:** probadas una ruta inexistente y un proyecto sin `CMakeLists.txt`.
- **Identificación de artefactos:** comprobada en el proyecto de ejemplo.
- **ESP32-S3:** compilación realizada en Linux y ejecución del firmware comprobada mediante QEMU.
- **Exportación de archivos BIN:** probada en Linux y mediante la API de la IDE.
- **Pruebas automatizadas:** 43 pruebas ejecutadas con `idf.py` simulado, con resultados satisfactorios.
- **Integración con la API de la IDE:** se completaron correctamente 18 de 21 pasos en una prueba conjunta de Archivo, Editor y Sketch. Se identificaron dos problemas relacionados con el módulo Archivo y uno relacionado con el mantenimiento de copias del backend.
- **Integración con la interfaz gráfica:** pendiente de validación mediante pruebas de interacción con Flutter.
- **Comunicación con Log/Monitorización:** pendiente de pruebas conjuntas.
- **Detección de puertos y carga física:** pendientes de validación con una placa real.
- **Compatibilidad con otras placas y bibliotecas:** pendiente de ampliar las pruebas para cada caso.

La compilación satisfactoria de los proyectos de ejemplo demuestra que el backend puede ejecutar el flujo de compilación para los objetivos probados. Las pruebas mediante API y QEMU aportan evidencia adicional sobre la comunicación con otros módulos y la ejecución del firmware, pero no sustituyen la validación completa desde la interfaz gráfica ni las pruebas con hardware físico.

Los resultados individuales, sus evidencias y los criterios de aceptación se encuentran registrados en la matriz de pruebas y en la bitácora del proyecto.

La compilacion satisfactoria del proyecto de ejemplo demuestra que el entorno puede compilar ese proyecto mediante el backend. No demuestra por si sola que el modulo Sketch este integrado o terminado.
