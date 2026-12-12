# _fix.py
import sys

file_path = r"C:\bms_autoglass\app\templates\estimates\estimates_editar.html"

with open(file_path, "r", encoding="utf-8-sig") as f:
    content = f.read()

# 1. Arreglar el cierre de la columna izquierda
# En el archivo actual, hay un </div> de más que rompe el grid. Lo eliminamos.
# Buscamos el bloque que va desde el cierre de Vehicle Details hasta el inicio de la columna derecha.
bad_structure = """                </div>



                </div>
            </div>
            <!-- RIGHT COLUMN: DETAILS & PARTS -->
            <div class="col-md-8">"""

# Si lo encontramos, lo reemplazamos por la estructura correcta (un solo cierre para el col-md-4)
good_structure = """                </div>
            </div>
            <!-- RIGHT COLUMN: DETAILS & PARTS -->
            <div class="col-md-8">"""

if content.count(bad_structure) == 1:
    content = content.replace(bad_structure, good_structure)
    print("INFO: Se corrigió el cierre de la columna izquierda.")
else:
    # Si no está exactamente así, intentamos una búsqueda más flexible (por si hay espacios extra)
    import re
    pattern = re.compile(r'</div>\s*</div>\s*<!-- RIGHT COLUMN: DETAILS & PARTS -->')
    if pattern.search(content):
        # Reemplazamos cualquier cantidad de espacios y cierres por solo uno
        content = re.sub(r'</div>\s*</div>\s*<!-- RIGHT COLUMN: DETAILS & PARTS -->', 
                         '</div>\n            <!-- RIGHT COLUMN: DETAILS & PARTS -->', 
                         content)
        print("INFO: Se corrigió el cierre de la columna usando regex.")
    else:
        print("ADVERTENCIA: No se encontró el patrón exacto, pero el archivo no se modificó.")

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)

print("OK: Script terminado. Revisa la pantalla con Ctrl+F5.")