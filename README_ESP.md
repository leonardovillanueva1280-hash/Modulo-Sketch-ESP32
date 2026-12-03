# Propuesta de ESP-IDF

- `src/esp_idf_backend.py`: adaptador que invoca `idf.py` (set-target, build y flash).
- `examples/hello_idf/`: proyecto de ejemplo en C.
- `docs/_ESP_IDF.md`: instrucciones y limitaciones de la migracion.

La compilacion real de `hello_idf` con ESP-IDF 6.1 se valido el 12/11/2026 (ver `evidence/`). La carga en una placa fisica sigue pendiente.
