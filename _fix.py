# _fix.py
import sys

file_path = r"C:\bms_autoglass\app\routers\estimates\estimates_callcenter.py"

with open(file_path, "r", encoding="utf-8-sig") as f:
    content = f.read()

# 1. Modificar el cálculo de fechas en "estimates_done_view"
# Buscamos el bloque exacto que está dentro de la función estimates_done_view
old_done_dates = """    if from_date:
        try:
            start_date = datetime.strptime(from_date, "%Y-%m-%d").date()
        except ValueError:
            start_date = date.today() - timedelta(days=7)
    else:
        start_date = date.today() - timedelta(days=7)

    if to_date:
        try:
            end_date = datetime.strptime(to_date, "%Y-%m-%d").date()
        except ValueError:
            end_date = date.today()
    else:
        end_date = date.today()

    if start_date > end_date:
        start_date, end_date = end_date, start_date

    # 2. Query base: TODOS los confirmados (con o sin invoice)"""

new_done_dates = """    if from_date:
        try:
            start_date = datetime.strptime(from_date, "%Y-%m-%d").date()
        except ValueError:
            start_date = date.today() - timedelta(days=7)
    else:
        start_date = date.today() - timedelta(days=7)

    if to_date:
        try:
            end_date = datetime.strptime(to_date, "%Y-%m-%d").date()
        except ValueError:
            end_date = date.today() + timedelta(days=4)
    else:
        # Si no se especifica fecha fin, sumamos 4 días a la fecha de inicio (o a hoy si no hay inicio)
        base_date = start_date if from_date else date.today()
        end_date = base_date + timedelta(days=4)

    if start_date > end_date:
        start_date, end_date = end_date, start_date

    # 2. Query base: TODOS los confirmados (con o sin invoice)"""

# Verificar que existe el bloque original exacto
if content.count(old_done_dates) != 1:
    print("ERROR: No se encontró el bloque de cálculo de fechas en 'Done'. Abortando.")
    sys.exit(1)

# Reemplazar
content = content.replace(old_done_dates, new_done_dates)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)

print("OK: Se agregaron 4 días al rango por defecto en 'Estimates Done'.")