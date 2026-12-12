# _fix_router.py
import sys
file_path = r"C:\bms_autoglass\app\routers\invoices\invoices_router.py"
with open(file_path, "r", encoding="utf-8-sig") as f:
    content = f.read()

# Agregar import
if "from app.models.invoices.insurance_company_model import InsuranceCompany" not in content:
    content = content.replace(
        "from app.models.company.user import User",
        "from app.models.company.user import User\nfrom app.models.invoices.insurance_company_model import InsuranceCompany"
    )

# En view_invoice, agregar insurances al contexto
old_context = """            "user_role": user_role
        }
    )"""
new_context = """            "user_role": user_role,
            "insurances": db.query(InsuranceCompany).order_by(InsuranceCompany.name.asc()).all()
        }
    )"""
if content.count(old_context) == 1:
    content = content.replace(old_context, new_context)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(content)
print("OK: Router actualizado con lista de aseguradoras.")