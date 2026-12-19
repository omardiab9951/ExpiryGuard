from contextlib import asynccontextmanager
from datetime import date, timedelta
import os
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import delete, func, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .database import Base, engine, ensure_schema_migrations, get_db
from . import auth, models, schemas
from .predictor import predictor


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations(engine)
    if os.getenv("SEED_DEMO_DATA", "true").lower() == "true":
        seed_demo_data()
    yield


app = FastAPI(
    title="ExpiryGuard API",
    version="1.0.0",
    description="Medicine inventory and expiry-risk prediction API",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


def effective_as_of(db: Session) -> date:
    """Use latest historical data date when dataset ends > 30 days before today; else today."""
    max_sale = db.scalar(select(func.max(models.Sale.sale_date)))
    max_stock = db.scalar(select(func.max(models.StockMovement.movement_date)))
    latest = max((d for d in (max_sale, max_stock) if d is not None), default=None)
    today = date.today()
    if latest is not None and (today - latest).days > 30:
        return latest
    return today


def invalidate_predictions(db: Session) -> None:
    db.execute(delete(models.Prediction))


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    admin = auth.get_current_admin(request)
    if not admin:
        return RedirectResponse(url="/login", status_code=302)
    resp = templates.TemplateResponse(request=request, name="index.html", context={"admin_username": admin})
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    if auth.get_current_admin(request):
        return RedirectResponse(url="/", status_code=302)
    resp = templates.TemplateResponse(request=request, name="login.html", context={})
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.post("/api/auth/login")
def login(payload: schemas.LoginIn, response: Response):
    if not auth.verify_admin_credentials(payload.username, payload.password):
        raise HTTPException(status_code=401, detail="Invalid admin username or password")
    username = auth.get_admin_username()
    auth.set_session_cookie(response, username)
    return {"authenticated": True, "username": username}


@app.post("/api/auth/logout")
def logout(response: Response):
    auth.clear_session_cookie(response)
    return {"authenticated": False}


@app.get("/api/auth/me")
def auth_me(admin: str = Depends(auth.require_admin)):
    return {"authenticated": True, "username": admin}


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(select(1))
        as_of = effective_as_of(db)
        return {
            "status": "ok",
            "database": "connected",
            "model": predictor.source,
            "model_version": predictor.version,
            "model_path": str(predictor.path),
            "model_error": predictor.load_error,
            "as_of_date": as_of.isoformat(),
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database connection failed") from exc


@app.get("/api/medicines", dependencies=[Depends(auth.require_admin)])
def list_medicines(db: Session = Depends(get_db)):
    rows = db.scalars(select(models.Medicine).order_by(models.Medicine.name_en)).all()
    return [medicine_dict(m) for m in rows]


def medicine_dict(m: models.Medicine) -> dict:
    return {
        "id": m.id,
        "drug_code": m.drug_code,
        "name_en": m.name_en,
        "name_ar": m.name_ar,
        "active_ingredient": m.active_ingredient,
        "manufacturer": m.manufacturer,
        "category": m.category,
        "route_group": m.route_group,
        "unit": m.unit,
        "mapping_status": m.mapping_status,
        "unit_price": float(m.unit_price),
    }


@app.post("/api/medicines", status_code=201, dependencies=[Depends(auth.require_admin)])
def create_medicine(payload: schemas.MedicineIn, db: Session = Depends(get_db)):
    item = models.Medicine(**payload.model_dump())
    db.add(item)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A medicine with this drug code already exists") from exc
    db.refresh(item)
    return medicine_dict(item)


@app.put("/api/medicines/{medicine_id}", dependencies=[Depends(auth.require_admin)])
def update_medicine(medicine_id: int, payload: schemas.MedicineIn, db: Session = Depends(get_db)):
    item = db.get(models.Medicine, medicine_id)
    if not item:
        raise HTTPException(404, "Medicine not found")
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    invalidate_predictions(db)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A medicine with this drug code already exists") from exc
    db.refresh(item)
    return medicine_dict(item)


@app.delete("/api/medicines/{medicine_id}", dependencies=[Depends(auth.require_admin)])
def delete_medicine(medicine_id: int, db: Session = Depends(get_db)):
    item = db.get(models.Medicine, medicine_id)
    if not item:
        raise HTTPException(404, "Medicine not found")
    db.delete(item)
    invalidate_predictions(db)
    db.commit()
    return {"message": "Medicine deleted"}


@app.get("/api/batches", dependencies=[Depends(auth.require_admin)])
def list_batches(
    db: Session = Depends(get_db),
    medicine_id: int | None = None,
    active_only: bool = True,
    limit: int = Query(5000, ge=1, le=50000),
):
    as_of = effective_as_of(db)
    stmt = select(models.Batch, models.Medicine).join(models.Medicine).order_by(models.Batch.expiry_date)
    if active_only:
        stmt = stmt.where(models.Batch.quantity > 0)
    if medicine_id is not None:
        stmt = stmt.where(models.Batch.medicine_id == medicine_id)
    stmt = stmt.limit(limit)
    return [batch_dict(b, m, as_of) for b, m in db.execute(stmt).all()]


def batch_dict(b: models.Batch, m: models.Medicine, as_of: date | None = None) -> dict:
    ref = as_of or date.today()
    return {
        "id": b.id,
        "medicine_id": b.medicine_id,
        "medicine_name": m.name_en,
        "medicine_name_ar": m.name_ar,
        "batch_code": b.batch_code,
        "quantity": b.quantity,
        "expiry_date": b.expiry_date.isoformat(),
        "purchase_price": float(b.purchase_price),
        "unit_price": float(m.unit_price),
        "days_to_expiry": (b.expiry_date - ref).days,
        "expiry_source": b.expiry_source,
    }


@app.post("/api/batches", status_code=201, dependencies=[Depends(auth.require_admin)])
def create_batch(payload: schemas.BatchIn, db: Session = Depends(get_db)):
    med = db.get(models.Medicine, payload.medicine_id)
    if not med:
        raise HTTPException(404, "Medicine not found")
    item = models.Batch(**payload.model_dump())
    db.add(item)
    invalidate_predictions(db)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A batch with this medicine, batch code, and expiry date already exists") from exc
    db.refresh(item)
    return batch_dict(item, med, effective_as_of(db))


@app.put("/api/batches/{batch_id}", dependencies=[Depends(auth.require_admin)])
def update_batch(batch_id: int, payload: schemas.BatchIn, db: Session = Depends(get_db)):
    item = db.get(models.Batch, batch_id)
    if not item:
        raise HTTPException(404, "Batch not found")
    med = db.get(models.Medicine, payload.medicine_id)
    if not med:
        raise HTTPException(404, "Medicine not found")
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    invalidate_predictions(db)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A batch with this medicine, batch code, and expiry date already exists") from exc
    db.refresh(item)
    return batch_dict(item, med, effective_as_of(db))


@app.delete("/api/batches/{batch_id}", dependencies=[Depends(auth.require_admin)])
def delete_batch(batch_id: int, db: Session = Depends(get_db)):
    item = db.get(models.Batch, batch_id)
    if not item:
        raise HTTPException(404, "Batch not found")
    db.delete(item)
    invalidate_predictions(db)
    db.commit()
    return {"message": "Batch deleted"}


@app.get("/api/sales", dependencies=[Depends(auth.require_admin)])
def list_sales(limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    stmt = (
        select(models.Sale, models.Medicine, models.Batch.batch_code)
        .join(models.Medicine, models.Sale.medicine_id == models.Medicine.id)
        .outerjoin(models.Batch, models.Sale.batch_id == models.Batch.id)
        .order_by(models.Sale.sale_date.desc(), models.Sale.id.desc())
        .limit(limit)
    )
    return [
        {
            "id": s.id,
            "medicine_id": s.medicine_id,
            "medicine_name": m.name_en,
            "batch_id": s.batch_id,
            "batch_code": b_code,
            "quantity": float(s.quantity),
            "sale_date": s.sale_date.isoformat(),
        }
        for s, m, b_code in db.execute(stmt).all()
    ]


@app.post("/api/sales", status_code=201, dependencies=[Depends(auth.require_admin)])
def create_sale(payload: schemas.SaleIn, db: Session = Depends(get_db)):
    medicine = db.get(models.Medicine, payload.medicine_id)
    if not medicine:
        raise HTTPException(404, "Medicine not found")
    as_of = effective_as_of(db)
    if payload.batch_id is not None:
        batch = db.get(models.Batch, payload.batch_id)
        if not batch or batch.medicine_id != medicine.id:
            raise HTTPException(404, "Batch not found for this medicine")
        if batch.expiry_date <= as_of:
            raise HTTPException(400, "Sale blocked: this batch is expired")
        if not float(payload.quantity).is_integer():
            raise HTTPException(400, "Linked batch sales must use whole units")
        qty_int = int(payload.quantity)
        if batch.quantity < qty_int:
            raise HTTPException(400, "Sale quantity exceeds available batch stock")
        batch.quantity -= qty_int
    sale = models.Sale(**payload.model_dump())
    db.add(sale)
    invalidate_predictions(db)
    db.commit()
    db.refresh(sale)
    return {
        "id": sale.id,
        "medicine_id": sale.medicine_id,
        "batch_id": sale.batch_id,
        "quantity": float(sale.quantity),
        "sale_date": sale.sale_date.isoformat(),
    }


def recompute_and_save_predictions(db: Session, as_of: date | None = None) -> list[dict]:
    as_of = as_of or effective_as_of(db)
    rows = db.execute(
        select(models.Batch, models.Medicine)
        .join(models.Medicine)
        .where(models.Batch.quantity > 0)
        .order_by(models.Batch.expiry_date)
    ).all()
    if not rows:
        db.execute(delete(models.Prediction))
        db.commit()
        return []

    since = as_of - timedelta(days=729)
    sales_rows = db.execute(
        select(models.Sale.medicine_id, models.Sale.sale_date, func.sum(models.Sale.quantity))
        .where(models.Sale.sale_date >= since, models.Sale.sale_date <= as_of)
        .group_by(models.Sale.medicine_id, models.Sale.sale_date)
    ).all()

    has_stock = db.scalar(select(models.StockMovement.id).limit(1)) is not None
    stock_eod_rows = None
    if has_stock:
        sm = models.StockMovement
        opening = db.execute(
            select(sm.medicine_id, sm.warehouse_id, sm.movement_date, sm.remaining_stock)
            .distinct(sm.medicine_id, sm.warehouse_id)
            .where(sm.movement_date < since)
            .order_by(
                sm.medicine_id,
                sm.warehouse_id,
                sm.movement_date.desc(),
                sm.movement_time.desc().nullslast(),
                sm.id.desc(),
            )
        ).all()
        window_eod = db.execute(
            select(sm.medicine_id, sm.warehouse_id, sm.movement_date, sm.remaining_stock)
            .distinct(sm.medicine_id, sm.warehouse_id, sm.movement_date)
            .where(sm.movement_date >= since, sm.movement_date <= as_of)
            .order_by(
                sm.medicine_id,
                sm.warehouse_id,
                sm.movement_date,
                sm.movement_time.desc().nullslast(),
                sm.id.desc(),
            )
        ).all()
        stock_eod_rows = opening + window_eod

    results = predictor.score_batches(rows, sales_rows, as_of=as_of, stock_eod_rows=stock_eod_rows)

    db.execute(delete(models.Prediction))
    if results:
        db.execute(
            insert(models.Prediction),
            [
                {
                    "batch_id": r["batch_id"],
                    "as_of_date": as_of,
                    "days_to_expiry": r["days_to_expiry"],
                    "predicted_daily_demand": r["predicted_daily_demand"],
                    "forecast_demand_until_expiry": r["forecast_demand_until_expiry"],
                    "predicted_unsold": r["predicted_unsold"],
                    "predicted_unsold_pessimistic": r["predicted_unsold_pessimistic"],
                    "egp_at_risk": r["egp_at_risk"],
                    "egp_at_risk_pessimistic": r["egp_at_risk_pessimistic"],
                    "risk_level": r["risk_level"],
                    "suggested_action": r["suggested_action"],
                    "model_source": r["model_source"],
                }
                for r in results
            ],
        )
    db.commit()
    return results


@app.get("/api/predictions", dependencies=[Depends(auth.require_admin)])
def get_predictions(recalculate: bool = False, as_of: date | None = None, db: Session = Depends(get_db)):
    target_as_of = as_of or effective_as_of(db)
    if not recalculate and as_of is None:
        active_count = db.scalar(select(func.count(models.Batch.id)).where(models.Batch.quantity > 0)) or 0
        if active_count == 0:
            return []
        cached = db.execute(
            select(models.Prediction, models.Batch, models.Medicine)
            .join(models.Batch, models.Prediction.batch_id == models.Batch.id)
            .join(models.Medicine, models.Batch.medicine_id == models.Medicine.id)
            .where(
                models.Batch.quantity > 0,
                models.Prediction.as_of_date == target_as_of,
                models.Prediction.model_source == predictor.source,
            )
        ).all()
        if len(cached) == active_count:
            items = [
                {
                    "batch_id": b.id,
                    "medicine_id": m.id,
                    "medicine": m.name_en,
                    "medicine_ar": m.name_ar,
                    "batch_code": b.batch_code,
                    "quantity": int(b.quantity),
                    "days_to_expiry": int(p.days_to_expiry),
                    "predicted_daily_demand": float(p.predicted_daily_demand),
                    "forecast_demand_until_expiry": float(p.forecast_demand_until_expiry),
                    "predicted_unsold": int(p.predicted_unsold),
                    "predicted_unsold_pessimistic": int(p.predicted_unsold_pessimistic),
                    "egp_at_risk": float(p.egp_at_risk),
                    "egp_at_risk_pessimistic": float(p.egp_at_risk_pessimistic),
                    "risk_level": p.risk_level,
                    "suggested_action": p.suggested_action,
                    "model_source": p.model_source,
                }
                for p, b, m in cached
            ]
            items.sort(key=lambda x: (0 if x["days_to_expiry"] <= 0 else 1, -x["egp_at_risk"]))
            return items
    return recompute_and_save_predictions(db, as_of=target_as_of)


@app.get("/api/dashboard", dependencies=[Depends(auth.require_admin)])
def dashboard_stats(db: Session = Depends(get_db)):
    as_of = effective_as_of(db)
    medicines = db.scalar(select(func.count(models.Medicine.id))) or 0
    batches = db.scalar(select(func.count(models.Batch.id)).where(models.Batch.quantity > 0)) or 0
    stock = db.scalar(select(func.coalesce(func.sum(models.Batch.quantity), 0))) or 0
    soon = (
        db.scalar(
            select(func.count(models.Batch.id)).where(
                models.Batch.quantity > 0,
                models.Batch.expiry_date >= as_of,
                models.Batch.expiry_date <= as_of + timedelta(days=90),
            )
        )
        or 0
    )
    predictions = get_predictions(db=db)
    return {
        "medicine_count": medicines,
        "active_batches": batches,
        "units_in_stock": int(stock),
        "at_risk_batches": sum(1 for p in predictions if p["predicted_unsold"] > 0),
        "egp_at_risk": round(sum(p["egp_at_risk"] for p in predictions), 2),
        "expiring_90_days": soon,
        "model_source": predictor.source,
        "as_of_date": as_of.isoformat(),
    }


@app.get("/api/analytics", dependencies=[Depends(auth.require_admin)])
def analytics(db: Session = Depends(get_db)):
    predictions = get_predictions(db=db)
    return {
        "total_batches": len(predictions),
        "at_risk": sum(p["predicted_unsold"] > 0 for p in predictions),
        "egp_at_risk": round(sum(p["egp_at_risk"] for p in predictions), 2),
        "risk_items": predictions[:8],
    }


def seed_demo_data():
    from .database import SessionLocal

    db = SessionLocal()
    try:
        if db.scalar(select(func.count(models.Medicine.id))) > 0:
            return
        sample = [
            ("Panadol Advance", "بانادول أدفانس", "Paracetamol", "GSK", 50.0, [("PA-2401", 40, 60, 35.0), ("PA-2402", 85, 210, 35.0)]),
            ("Augmentin 1g", "أوجمنتين", "Amoxicillin + Clavulanic acid", "GSK", 180.0, [("AU-118", 24, 38, 145.0)]),
            ("Brufen 400mg", "بروفين", "Ibuprofen", "Abbott", 45.0, [("BR-552", 70, 145, 32.0)]),
            ("Cetal 500mg", "سيتال", "Paracetamol", "EVA Pharma", 30.0, [("CE-903", 100, 320, 20.0)]),
        ]
        for name, ar, ingredient, maker, price, batches in sample:
            med = models.Medicine(
                name_en=name, name_ar=ar, active_ingredient=ingredient, manufacturer=maker, unit_price=price
            )
            db.add(med)
            db.flush()
            for code, qty, days, cost in batches:
                db.add(
                    models.Batch(
                        medicine_id=med.id,
                        batch_code=code,
                        quantity=qty,
                        expiry_date=date.today() + timedelta(days=days),
                        purchase_price=cost,
                    )
                )
            for ago, qty in [(1, 3), (3, 2), (5, 4), (8, 2), (12, 3), (16, 2), (21, 3), (26, 2)]:
                db.add(models.Sale(medicine_id=med.id, quantity=qty, sale_date=date.today() - timedelta(days=ago)))
        db.commit()
    finally:
        db.close()
