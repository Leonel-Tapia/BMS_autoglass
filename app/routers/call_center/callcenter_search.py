# PATH: app/routers/call_center/callcenter_search.py | UPDATED: 2026-12-06 (plate in JSON)

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.services.call_center.call_center_service import CallCenterService
from app.models.estimates.estimate_model import Estimate
from app.core.template_loader import jinja as templates

router = APIRouter(prefix="/call_center", tags=["Call Center Search"])

# --- 1. RUTA PARA BUSQUEDA DINAMICA (JSON) ---
@router.get("/search-json")
def search_json(name: str = "", phone: str = "", plate: str = "", db: Session = Depends(get_db)):
    service = CallCenterService(db)
    customers = service.search_customers_dynamic(name, phone, plate)

    if not customers:
        return []

    # Obtener la placa más reciente de cada cliente (una sola consulta)
    customer_ids = [c.id for c in customers]
    latest_estimates = db.query(Estimate.customer_id, Estimate.vehicle_plate)\
        .filter(Estimate.customer_id.in_(customer_ids), Estimate.vehicle_plate.isnot(None))\
        .order_by(Estimate.customer_id, Estimate.id.desc())\
        .all()

    plate_map = {}
    for cid, plate_val in latest_estimates:
        if cid not in plate_map and plate_val:
            plate_map[cid] = plate_val

    return [
        {
            "id": c.id,
            "name": c.name,
            "phone": c.phone or c.contact_phone or getattr(c, "phone_numeric", None) or getattr(c, "contact_phone_numeric", None),
            "mood": c.mood,
            "address": c.address,
            "city": c.city,
            "customer_type": c.customer_type,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "has_geocode": (c.latitude is not None and c.longitude is not None),
            "plate": plate_map.get(c.id, "")
        } for c in customers
    ]

# --- 2. RUTA ORIGINAL DE RENDERIZADO ---
@router.get("/search", response_class=HTMLResponse)
def search_page(request: Request, query: str = "", db: Session = Depends(get_db)):

    # 🔒 Validate session
    if "user_id" not in request.session:
        return RedirectResponse(url="/auth/login", status_code=303)

    # 🔒 Validate role
    role = str(request.session.get("role", "")).strip().lower()
    if role != "sales":
        return RedirectResponse(url="/auth/login", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="call_center/callcenter_search.html",
        context={"request": request}
    )