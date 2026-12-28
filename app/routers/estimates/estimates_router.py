# /app/routers/estimates/estimates_router.py | Updated: 2026-09-25 (safe numeric parsing)
from fastapi import APIRouter, Request, Depends, Form, HTTPException, Path, status, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from datetime import datetime
from typing import List, Optional
from app.database.database import get_db
from app.core.template_loader import jinja as templates

from app.models.estimates.estimate_model import Estimate, EstimateDetail
from app.models.estimates.estimate_glass_model import EstimateGlass
from app.models.customers.customer_model import Customer
from app.models.inventory.year_model import Year
from app.models.inventory.time_model import TimeCatalog
from app.models.invoices.invoice_model import Invoice
from app.models.company.company import Company
from app.models.invoices.insurance_company_model import InsuranceCompany
from app.models.company.user import User

router = APIRouter(
    prefix="/estimates",
    tags=["estimates"]
)


# ============================================================
# HELPERS: convertir de forma segura strings vacios / invalidos
# ============================================================
def _safe_float(v, default: float = 0.0) -> float:
    """Convierte a float sin romper si el valor viene vacio o invalido."""
    try:
        if v is None:
            return default
        s = str(v).strip()
        if s == "":
            return default
        return float(s)
    except (ValueError, TypeError):
        return default


def _safe_int(v, default: int = 0) -> int:
    """Convierte a int sin romper si el valor viene vacio o invalido."""
    try:
        if v is None:
            return default
        s = str(v).strip()
        if s == "":
            return default
        return int(float(s))
    except (ValueError, TypeError):
        return default


def _safe_str(v, default: str = "") -> str:
    """Devuelve string limpio, sin None."""
    if v is None:
        return default
    return str(v).strip()


# ============================================================
# 0. CHECK AVAILABILITY ENDPOINT (AJAX / MODAL)
# ============================================================
@router.get("/invoices/check")
def check_availability(
    date: str,
    time: str,
    service_type: str,
    exclude_estimate_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    clean_time = time[:5] if time else ""

    estimates = db.query(Estimate).filter(
        Estimate.estimated_appointment_date == date,
        Estimate.service_type == service_type.upper(),
        Estimate.status != "Void"
    ).all()

    estimate_exists = any(
        str(est.estimated_appointment_time)[:5] == clean_time
        and (not exclude_estimate_id or est.id != exclude_estimate_id)
        for est in estimates
    )

    invoice_exists = False
    is_occupied = estimate_exists or invoice_exists

    return {"exists": is_occupied}

@router.get("/invoices/check_bulk")
def check_availability_bulk(
    date: str,
    service_type: str,
    exclude_estimate_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    service_type_upper = service_type.upper()
    
    # 1. Estimados ocupados en esa fecha y servicio
    estimates = db.query(Estimate).filter(
        Estimate.estimated_appointment_date == date,
        Estimate.service_type == service_type_upper,
        Estimate.status != "Void"
    ).all()
    
    occupied_times = set()
    for est in estimates:
        if exclude_estimate_id and est.id == exclude_estimate_id:
            continue
        if est.estimated_appointment_time:
            occupied_times.add(str(est.estimated_appointment_time)[:5])
            
    # 2. Facturas (Invoices) ocupadas en esa fecha
    # Nota: Invoice no tiene service_type en la BD, por lo que se bloquea la hora globalmente
    invoices = db.query(Invoice).filter(
        Invoice.estimated_appointment_date == date,
        Invoice.status != "Void"
    ).all()
    
    for inv in invoices:
        if inv.estimated_appointment_time:
            occupied_times.add(str(inv.estimated_appointment_time)[:5])
            
    return {"occupied": list(occupied_times)}


# ============================================================
# 1. NEW ESTIMATE VIEW
# ============================================================
@router.get("/new/{customer_id}", response_class=HTMLResponse)
def create_estimate_view(
    customer_id: int, 
    request: Request, 
    origin: Optional[str] = None, 
    db: Session = Depends(get_db)
):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    years = db.query(Year).order_by(Year.year.desc()).all()
    times = db.query(TimeCatalog).order_by(TimeCatalog.time_value.asc()).all()
    company = db.query(Company).first()
    insurances = db.query(InsuranceCompany).order_by(InsuranceCompany.name.asc()).all()
    technicians = db.query(User).filter(User.role == 'TECHNICIAN').all()

    return templates.TemplateResponse(
        request=request,
        name="estimates/estimates_add.html",
        context={
            "customer": customer,
            "estimate": None,
            "years": years,
            "times": times,
            "company": company,
            "origin": origin,
            "insurances": insurances,
            "technicians": technicians
        }
    )


# ============================================================
# 2. EDIT EXISTING ESTIMATE VIEW
# ============================================================
@router.get("/edit/{estimate_id}", response_class=HTMLResponse)
def edit_estimate_view(
    estimate_id: int, 
    request: Request, 
    origin: Optional[str] = None,
    selected_date: Optional[str] = None,
    next: Optional[str] = None,
    db: Session = Depends(get_db)
):
    estimate = db.query(Estimate).filter(Estimate.id == estimate_id).first()
    if not estimate:
        return RedirectResponse("/customers/list", status_code=303)

    customer = db.query(Customer).filter(Customer.id == estimate.customer_id).first()
    estimate_details = db.query(EstimateDetail).filter(EstimateDetail.estimate_id == estimate_id).all()
    estimate_glasses = db.query(EstimateGlass).filter(EstimateGlass.estimate_id == estimate_id).order_by(EstimateGlass.id.asc()).all()
    
    years = db.query(Year).order_by(Year.year.desc()).all()
    times = db.query(TimeCatalog).order_by(TimeCatalog.time_value.asc()).all()
    company = db.query(Company).first()
    insurances = db.query(InsuranceCompany).order_by(InsuranceCompany.name.asc()).all()
    technicians = db.query(User).filter(User.role == 'TECHNICIAN').all()

    # Capturar de donde viene el usuario (Referer o parametro next)
    referer = next or request.headers.get("referer")

    return templates.TemplateResponse(
        request=request,
        name="estimates/estimates_editar.html",
        context={
            "customer": customer,
            "estimate": estimate,
            "estimate_details": estimate_details,
            "estimate_glasses": estimate_glasses,
            "years": years,
            "times": times,
            "company": company,
            "origin": origin,
            "selected_date": selected_date,
            "next": referer or "",
            "insurances": insurances,
            "technicians": technicians
        }
    )


# ============================================================
# 2.5 AFTER SAVE VIEW
# ============================================================
@router.get("/after_save/{estimate_id}", response_class=HTMLResponse)
def after_save_view(
    estimate_id: int, 
    request: Request, 
    origin: Optional[str] = None, 
    db: Session = Depends(get_db)
):
    estimate = db.query(Estimate).filter(Estimate.id == estimate_id).first()
    if not estimate:
        raise HTTPException(status_code=404, detail="Estimate not found")
    
    history = db.query(Estimate)\
        .filter(Estimate.customer_id == estimate.customer_id)\
        .order_by(Estimate.id.desc())\
        .limit(3).all()

    return templates.TemplateResponse(
        request=request,
        name="estimates/estimate_after_save.html",
        context={
            "estimate": estimate,
            "estimate_id": estimate_id,
            "customer_id": estimate.customer_id,
            "history": history,
            "origin": origin 
        }
    )


# ============================================================
# 3. SAVE ESTIMATE (POST) - CON FILTRO DE FILAS VACÍAS
# ============================================================
@router.post("/save")
def save_estimate(
    request: Request,
    customer_id: str = Form(...),
    estimate_id: str = Form(""),
    service_type: str = Form(""),
    vehicle_year_id: str = Form(""),
    vehicle_vin: Optional[str] = Form(None),
    vehicle_make: Optional[str] = Form(None),
    vehicle_model: Optional[str] = Form(None),
    vehicle_plate: Optional[str] = Form(None),
    estimated_appointment_date: Optional[str] = Form(None),
    estimated_appointment_time: Optional[str] = Form(None),
    labor: str = Form("0"),
    mat: str = Form("0"),
    misc: str = Form("0"),
    subtotal: str = Form("0"),
    tax_total: str = Form("0"),
    total_amount: str = Form("0"),
    alt_full_name: Optional[str] = Form(None),
    alt_phone: Optional[str] = Form(None),
    alt_relationship: Optional[str] = Form(None),
    mobile_fee_override: Optional[str] = Form(None),
    origin: Optional[str] = Form(None),
    next: Optional[str] = Form(None),
    selected_date: Optional[str] = Form(None),
    product_name: List[str] = Form(..., alias="product_name[]"),
    description: List[str] = Form([], alias="description[]"),
    quantity: List[str] = Form([], alias="quantity[]"),
    cost: List[str] = Form([], alias="cost[]"),
    price: List[str] = Form([], alias="price[]"),
    is_taxable: List[str] = Form(None, alias="is_taxable[]"),
    tax_amount: List[str] = Form([], alias="tax_amount[]"),
    # NUEVOS CAMPOS INSURANCE Y ADAS
    insurance_company_id: Optional[str] = Form(None),
    insurance_claim_number: Optional[str] = Form(None),
    insurance_policy_number: Optional[str] = Form(None),
    insurance_adjuster_name: Optional[str] = Form(None),
    insurance_adjuster_phone: Optional[str] = Form(None),
    insurance_adjuster_email: Optional[str] = Form(None),
    insurance_claim_date: Optional[str] = Form(None),
    date_of_loss: Optional[str] = Form(None),
    insurance_amount: Optional[str] = Form(None),
    customer_amount: Optional[str] = Form(None),
    insurance_status: Optional[str] = Form(None),
    nags_part_number: Optional[str] = Form(None),
    glass_origin: Optional[str] = Form(None),
    adas_required: Optional[str] = Form(None),
    adas_method: Optional[str] = Form(None),
    adas_scan_reference: Optional[str] = Form(None),
    technician_id: Optional[str] = Form(None),
    # NUEVOS CAMPOS GLASS (Punto 3: multiples vidrios)
    glass_position: List[str] = Form([], alias="glass_position[]"),
    glass_nags_code: List[str] = Form([], alias="glass_nags_code[]"),
    glass_description: List[str] = Form([], alias="glass_description[]"),
    glass_type: List[str] = Form([], alias="glass_type[]"),
    glass_origin_list: List[str] = Form([], alias="glass_origin[]"),
    glass_reviewed: List[str] = Form([], alias="glass_reviewed[]"),
    db: Session = Depends(get_db)
):
    current_username = request.session.get("username")

    # ===== Convertir campos numéricos de forma segura =====
    customer_id_int = _safe_int(customer_id)
    vehicle_year_id_int = _safe_int(vehicle_year_id)
    labor_f = _safe_float(labor)
    mat_f = _safe_float(mat)
    misc_f = _safe_float(misc)
    subtotal_f = _safe_float(subtotal)
    tax_total_f = _safe_float(tax_total)
    total_amount_f = _safe_float(total_amount)

    new_estimate = Estimate(
        customer_id=customer_id_int,
        service_type=service_type or "Mobile",
        vehicle_year_id=vehicle_year_id_int,
        vehicle_vin=vehicle_vin,
        vehicle_make=vehicle_make,
        vehicle_model=vehicle_model,
        vehicle_plate=vehicle_plate,
        estimated_appointment_date=estimated_appointment_date,
        estimated_appointment_time=estimated_appointment_time,
        labor_cost=labor_f,
        materials_cost=mat_f,
        misc_cost=misc_f,
        subtotal=subtotal_f,
        tax=tax_total_f,
        total=total_amount_f,
        alt_contact_name=alt_full_name,
        alt_contact_phone=alt_phone,
        alt_contact_relation=alt_relationship,
        mobile_fee_override=(mobile_fee_override == "true"),
        status="Estimate",
        operator_username=current_username,
        # GUARDAR INSURANCE Y ADAS
        insurance_company_id=_safe_int(insurance_company_id) if insurance_company_id else None,
        insurance_claim_number=insurance_claim_number,
        insurance_policy_number=insurance_policy_number,
        insurance_adjuster_name=insurance_adjuster_name,
        insurance_adjuster_phone=insurance_adjuster_phone,
        insurance_adjuster_email=insurance_adjuster_email,
        insurance_claim_date=insurance_claim_date if insurance_claim_date else None,
        date_of_loss=date_of_loss if date_of_loss else None,
        insurance_amount=_safe_float(insurance_amount),
        customer_amount=_safe_float(customer_amount),
        insurance_status=insurance_status,
        nags_part_number=nags_part_number,
        glass_origin=glass_origin,
        adas_required=(adas_required == "on"),
        adas_method=adas_method,
        adas_scan_reference=adas_scan_reference,
        technician_id=_safe_int(technician_id) if technician_id else None,
    )
    db.add(new_estimate)
    db.commit()
    db.refresh(new_estimate)
    target_id = new_estimate.id

    tax_list = is_taxable if is_taxable else []
    
    # ============================================================
    # FILTRAR FILAS VACÍAS - Ignorar filas sin product_name
    # ============================================================
    for i in range(len(product_name)):
        pname = _safe_str(product_name[i]) if i < len(product_name) else ""

        # Si el nombre del producto está vacío, saltar esta fila
        if not pname:
            continue

        # Convertir valores numéricos de forma segura
        qty_val = _safe_int(quantity[i] if i < len(quantity) else "1", default=1)
        cost_val = _safe_float(cost[i] if i < len(cost) else "0")
        price_val = _safe_float(price[i] if i < len(price) else "0")
        tax_val = _safe_float(tax_amount[i] if i < len(tax_amount) else "0")

        # Si no tiene precio, saltar
        if price_val <= 0:
            continue

        is_tax = "on" in str(tax_list[i]) if i < len(tax_list) else False
        desc = _safe_str(description[i]) if i < len(description) else ""

        new_detail = EstimateDetail(
            estimate_id=target_id,
            product_name=pname,
            description=desc,
            quantity=qty_val if qty_val > 0 else 1,
            cost=cost_val,
            price=price_val,
            is_taxable=is_tax,
            tax_amount=tax_val,
            part_number=pname,
            supplier=None
        )
        db.add(new_detail)
    # ============================================================
    # GUARDAR VIDRIOS (Punto 3) - Ignorar filas sin position
    # ============================================================
    glass_reviewed_list = glass_reviewed if glass_reviewed else []
    for i in range(len(glass_position)):
        gpos = _safe_str(glass_position[i]) if i < len(glass_position) else ""
        if not gpos:
            continue
        gnags = _safe_str(glass_nags_code[i]) if i < len(glass_nags_code) else ""
        gdesc = _safe_str(glass_description[i]) if i < len(glass_description) else ""
        gtype = _safe_str(glass_type[i]) if i < len(glass_type) else ""
        gorig = _safe_str(glass_origin_list[i]) if i < len(glass_origin_list) else ""
        grev = "on" in str(glass_reviewed_list[i]) if i < len(glass_reviewed_list) else False
        new_glass = EstimateGlass(
            estimate_id=target_id,
            position=gpos,
            nags_code=gnags,
            description=gdesc,
            glass_type=gtype,
            origin=gorig,
            quantity=1,
            reviewed=grev,
        )
        db.add(new_glass)
    
    db.commit()

    resolved_origin = origin or (request.query_params.get('origin') if request else None)
    
    if next and next != 'None' and next != '':
        url = next
    elif resolved_origin == 'call_center' and selected_date and selected_date != 'None':
        url = '/call_center/daily_estimates?date=' + selected_date
    else:
        url = '/call_center/lookup/' + str(customer_id_int)
    
    return RedirectResponse(url=url, status_code=303)


# ============================================================
# 3.5 UPDATE ESTIMATE (POST) - CON FILTRO DE FILAS VACÍAS
# ============================================================
@router.post("/update/{estimate_id}")
def update_estimate(
    estimate_id: int = Path(...),
    request: Request = None,
    origin: Optional[str] = Form(None),
    selected_date: Optional[str] = Form(None),
    next: Optional[str] = Form(None),
    customer_id: str = Form(...),
    service_type: str = Form("Mobile"),
    vehicle_year_id: str = Form(""),
    vehicle_vin: Optional[str] = Form(None),
    vehicle_make: Optional[str] = Form(None),
    vehicle_model: Optional[str] = Form(None),
    vehicle_plate: Optional[str] = Form(None),
    estimated_appointment_date: Optional[str] = Form(None),
    estimated_appointment_time: Optional[str] = Form(None),
    labor: str = Form("0"),
    mat: str = Form("0"),
    misc: str = Form("0"),
    subtotal: str = Form("0"),
    tax_total: str = Form("0"),
    total_amount: str = Form("0"),
    alt_full_name: Optional[str] = Form(None),
    alt_phone: Optional[str] = Form(None),
    alt_relationship: Optional[str] = Form(None),
    mobile_fee_override: Optional[str] = Form(None),
    product_name: List[str] = Form([], alias="product_name[]"),
    description: List[str] = Form([], alias="description[]"),
    quantity: List[str] = Form([], alias="quantity[]"),
    cost: List[str] = Form([], alias="cost[]"),
    price: List[str] = Form([], alias="price[]"),
    is_taxable: List[str] = Form(None, alias="is_taxable[]"),
    tax_amount: List[str] = Form([], alias="tax_amount[]"),
    # NUEVOS CAMPOS INSURANCE Y ADAS
    insurance_company_id: Optional[str] = Form(None),
    insurance_claim_number: Optional[str] = Form(None),
    insurance_policy_number: Optional[str] = Form(None),
    insurance_adjuster_name: Optional[str] = Form(None),
    insurance_adjuster_phone: Optional[str] = Form(None),
    insurance_adjuster_email: Optional[str] = Form(None),
    insurance_claim_date: Optional[str] = Form(None),
    date_of_loss: Optional[str] = Form(None),
    insurance_amount: Optional[str] = Form(None),
    customer_amount: Optional[str] = Form(None),
    insurance_status: Optional[str] = Form(None),
    nags_part_number: Optional[str] = Form(None),
    glass_origin: Optional[str] = Form(None),
    adas_required: Optional[str] = Form(None),
    adas_method: Optional[str] = Form(None),
    adas_scan_reference: Optional[str] = Form(None),
    technician_id: Optional[str] = Form(None),
    # NUEVOS CAMPOS GLASS (Punto 3: multiples vidrios)
    glass_position: List[str] = Form([], alias="glass_position[]"),
    glass_nags_code: List[str] = Form([], alias="glass_nags_code[]"),
    glass_description: List[str] = Form([], alias="glass_description[]"),
    glass_type: List[str] = Form([], alias="glass_type[]"),
    glass_origin_list: List[str] = Form([], alias="glass_origin[]"),
    glass_reviewed: List[str] = Form([], alias="glass_reviewed[]"),
    db: Session = Depends(get_db)
):
    target_id = estimate_id
    est = db.query(Estimate).filter(Estimate.id == target_id).first()

    # ===== Convertir campos numéricos de forma segura =====
    customer_id_int = _safe_int(customer_id)
    vehicle_year_id_int = _safe_int(vehicle_year_id)
    labor_f = _safe_float(labor)
    mat_f = _safe_float(mat)
    misc_f = _safe_float(misc)
    subtotal_f = _safe_float(subtotal)
    tax_total_f = _safe_float(tax_total)
    total_amount_f = _safe_float(total_amount)
    
    if est:
        est.service_type = service_type
        est.vehicle_year_id = vehicle_year_id_int
        est.vehicle_vin = vehicle_vin
        est.vehicle_make = vehicle_make
        est.vehicle_model = vehicle_model
        est.vehicle_plate = vehicle_plate
        est.estimated_appointment_date = estimated_appointment_date
        est.estimated_appointment_time = estimated_appointment_time
        est.labor_cost = labor_f
        est.materials_cost = mat_f
        est.misc_cost = misc_f
        est.subtotal = subtotal_f
        est.tax = tax_total_f
        est.total = total_amount_f
        est.alt_contact_name = alt_full_name
        est.alt_contact_phone = alt_phone
        est.alt_contact_relation = alt_relationship
        est.mobile_fee_override = (mobile_fee_override == "true")
        
        # ACTUALIZAR INSURANCE Y ADAS
        est.insurance_company_id = _safe_int(insurance_company_id) if insurance_company_id else None
        est.insurance_claim_number = insurance_claim_number
        est.insurance_policy_number = insurance_policy_number
        est.insurance_adjuster_name = insurance_adjuster_name
        est.insurance_adjuster_phone = insurance_adjuster_phone
        est.insurance_adjuster_email = insurance_adjuster_email
        est.insurance_claim_date = insurance_claim_date if insurance_claim_date else None
        est.date_of_loss = date_of_loss if date_of_loss else None
        est.insurance_amount = _safe_float(insurance_amount)
        est.customer_amount = _safe_float(customer_amount)
        est.insurance_status = insurance_status
        est.nags_part_number = nags_part_number
        est.glass_origin = glass_origin
        est.adas_required = (adas_required == "on")
        est.adas_method = adas_method
        est.adas_scan_reference = adas_scan_reference
        est.technician_id = _safe_int(technician_id) if technician_id else None
        
        db.query(EstimateDetail).filter(EstimateDetail.estimate_id == target_id).delete()
        db.query(EstimateGlass).filter(EstimateGlass.estimate_id == target_id).delete()
        db.commit()

    tax_list = is_taxable if is_taxable else []
    
    # ============================================================
    # FILTRAR FILAS VACÍAS - Ignorar filas sin product_name
    # ============================================================
    for i in range(len(product_name)):
        pname = _safe_str(product_name[i]) if i < len(product_name) else ""

        # Si el nombre del producto está vacío, saltar esta fila
        if not pname:
            continue

        # Convertir valores numéricos de forma segura
        qty_val = _safe_int(quantity[i] if i < len(quantity) else "1", default=1)
        cost_val = _safe_float(cost[i] if i < len(cost) else "0")
        price_val = _safe_float(price[i] if i < len(price) else "0")
        tax_val = _safe_float(tax_amount[i] if i < len(tax_amount) else "0")

        # Si no tiene precio, saltar
        if price_val <= 0:
            continue

        is_tax = "on" in str(tax_list[i]) if i < len(tax_list) else False
        desc = _safe_str(description[i]) if i < len(description) else ""

        new_detail = EstimateDetail(
            estimate_id=target_id,
            product_name=pname,
            description=desc,
            quantity=qty_val if qty_val > 0 else 1,
            cost=cost_val,
            price=price_val,
            is_taxable=is_tax,
            tax_amount=tax_val,
            part_number=pname,
            supplier=None
        )
        db.add(new_detail)
    # ============================================================
    # GUARDAR VIDRIOS (Punto 3) - Ignorar filas sin position
    # ============================================================
    glass_reviewed_list = glass_reviewed if glass_reviewed else []
    for i in range(len(glass_position)):
        gpos = _safe_str(glass_position[i]) if i < len(glass_position) else ""
        if not gpos:
            continue
        gnags = _safe_str(glass_nags_code[i]) if i < len(glass_nags_code) else ""
        gdesc = _safe_str(glass_description[i]) if i < len(glass_description) else ""
        gtype = _safe_str(glass_type[i]) if i < len(glass_type) else ""
        gorig = _safe_str(glass_origin_list[i]) if i < len(glass_origin_list) else ""
        grev = "on" in str(glass_reviewed_list[i]) if i < len(glass_reviewed_list) else False
        new_glass = EstimateGlass(
            estimate_id=target_id,
            position=gpos,
            nags_code=gnags,
            description=gdesc,
            glass_type=gtype,
            origin=gorig,
            quantity=1,
            reviewed=grev,
        )
        db.add(new_glass)
    
    db.commit()
    
    resolved_origin = origin or (request.query_params.get("origin") if request else None)
    origin_param = f"?origin={resolved_origin}" if resolved_origin else ""
    
    if next and next != 'None' and next != '':
        final_url = next
    elif origin == 'call_center' and selected_date and selected_date != 'None':
        final_url = f"/call_center/daily_estimates?date={selected_date}"
    else:
        final_url = f"/call_center/lookup/{customer_id_int}"
    return RedirectResponse(url=final_url, status_code=303)


# ============================================================
# 4. VOID ESTIMATE
# ============================================================
@router.post("/void/{estimate_id}")
def void_estimate(
    estimate_id: int,
    request: Request,
    reason: str = Form(...),
    db: Session = Depends(get_db)
):
    estimate = db.query(Estimate).filter(Estimate.id == estimate_id).first()
    if not estimate:
        raise HTTPException(status_code=404, detail="El estimado no existe.")

    if estimate.status in ["Void", "Voided"]:
        raise HTTPException(status_code=400, detail="Este estimado ya se encuentra anulado.")

    if estimate.invoice_number:
        raise HTTPException(status_code=400, detail="No se puede anular un estimado que ya ha sido facturado.")

    current_username = request.session.get("username") or "System"

    estimate.status = "Void"
    estimate.void_reason = reason
    estimate.voided_at = datetime.utcnow()
    estimate.voided_by = current_username

    db.commit()

    return RedirectResponse(url=f"/estimates/after_save/{estimate_id}", status_code=303)


# ==============================================================================
# BMS AUTOGLASS - DUPLICATE ESTIMATE FEATURE
# ==============================================================================
@router.get("/duplicate/{estimate_id}")
def duplicate_estimate(
    estimate_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    original_estimate = db.query(Estimate).filter(Estimate.id == estimate_id).first()
    if not original_estimate:
        raise HTTPException(status_code=404, detail="Estimate not found for duplication.")

    current_username = request.session.get("username") or "System"

    new_estimate = Estimate(
        customer_id=original_estimate.customer_id,
        service_type=original_estimate.service_type,
        vehicle_year_id=original_estimate.vehicle_year_id,
        vehicle_vin=original_estimate.vehicle_vin,
        vehicle_make=original_estimate.vehicle_make,
        vehicle_model=original_estimate.vehicle_model,
        vehicle_plate=original_estimate.vehicle_plate,
        estimated_appointment_date=original_estimate.estimated_appointment_date,
        estimated_appointment_time=original_estimate.estimated_appointment_time,
        labor_cost=original_estimate.labor_cost,
        materials_cost=original_estimate.materials_cost,
        misc_cost=original_estimate.misc_cost,
        subtotal=original_estimate.subtotal,
        tax=original_estimate.tax,
        total=original_estimate.total,
        alt_contact_name=original_estimate.alt_contact_name,
        alt_contact_phone=original_estimate.alt_contact_phone,
        alt_contact_relation=original_estimate.alt_contact_relation,
        mobile_fee_override=original_estimate.mobile_fee_override,
        status="Estimate",
        operator_username=current_username
    )
    db.add(new_estimate)
    db.commit()
    db.refresh(new_estimate)
    new_target_id = new_estimate.id

    original_details = db.query(EstimateDetail).filter(EstimateDetail.estimate_id == estimate_id).all()
    for detail in original_details:
        new_detail = EstimateDetail(
            estimate_id=new_target_id,
            product_name=detail.product_name,
            description=detail.description,
            quantity=detail.quantity,
            cost=detail.cost,
            price=detail.price,
            is_taxable=detail.is_taxable,
            tax_amount=detail.tax_amount,
            part_number=detail.part_number,
            supplier=detail.supplier
        )
        db.add(new_detail)
    # ============================================================
    # Punto 3: copiar vidrios (estimate_glasses) al duplicado
    # ============================================================
    original_glasses = db.query(EstimateGlass).filter(EstimateGlass.estimate_id == estimate_id).all()
    for glass in original_glasses:
        new_glass = EstimateGlass(
            estimate_id=new_target_id,
            position=glass.position,
            nags_code=glass.nags_code,
            description=glass.description,
            glass_type=glass.glass_type,
            origin=glass.origin,
            quantity=glass.quantity,
            reviewed=glass.reviewed
        )
        db.add(new_glass)

    db.commit()

    return RedirectResponse(url=f"/estimates/edit/{new_target_id}?origin=estimate_edit", status_code=303)
