from datetime import date, datetime, time
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


class Medicine(Base):
    __tablename__ = "medicines"
    __table_args__ = (
        CheckConstraint("unit_price >= 0", name="ck_medicines_unit_price_nonneg"),
        CheckConstraint("unit_price_idr IS NULL OR unit_price_idr >= 0", name="ck_medicines_unit_price_idr_nonneg"),
        CheckConstraint(
            "mapping_status IS NULL OR mapping_status IN ('confirmed', 'approximate', 'unmapped')",
            name="ck_medicines_mapping_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    drug_code: Mapped[str | None] = mapped_column(String(32), unique=True)
    name_en: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    name_ar: Mapped[str | None] = mapped_column(String(255))
    name_source_id: Mapped[str | None] = mapped_column(String(255))
    active_ingredient: Mapped[str | None] = mapped_column(Text)
    ingredient_found: Mapped[str | None] = mapped_column(String(100))
    manufacturer: Mapped[str | None] = mapped_column(String(255))
    category: Mapped[str | None] = mapped_column(String(32), index=True)
    unit: Mapped[str | None] = mapped_column(String(32))
    route_group: Mapped[str | None] = mapped_column(String(32), index=True)
    route_eg: Mapped[str | None] = mapped_column(String(32))
    strength_mg: Mapped[float | None] = mapped_column(Numeric(14, 4))
    unit_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0, server_default="0")
    unit_price_idr: Mapped[float | None] = mapped_column(Numeric(14, 2))
    mapping_status: Mapped[str | None] = mapped_column(String(20))
    status_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    batches: Mapped[list["Batch"]] = relationship(back_populates="medicine", cascade="all, delete-orphan")
    sales: Mapped[list["Sale"]] = relationship(back_populates="medicine", cascade="all, delete-orphan")
    stock_movements: Mapped[list["StockMovement"]] = relationship(
        back_populates="medicine", cascade="all, delete-orphan"
    )


class Warehouse(Base):
    __tablename__ = "warehouses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    stock_movements: Mapped[list["StockMovement"]] = relationship(back_populates="warehouse")


class Supplier(Base):
    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    stock_movements: Mapped[list["StockMovement"]] = relationship(back_populates="supplier")


class Batch(Base):
    __tablename__ = "batches"
    __table_args__ = (
        UniqueConstraint("medicine_id", "batch_code", "expiry_date", name="uq_batches_med_code_expiry"),
        CheckConstraint("quantity >= 0", name="ck_batches_quantity_nonneg"),
        CheckConstraint("purchase_price >= 0", name="ck_batches_purchase_price_nonneg"),
        CheckConstraint("expiry_source IN ('manual', 'sales_file', 'synthetic')", name="ck_batches_expiry_source"),
        Index("ix_batches_active_expiry", "expiry_date", postgresql_where=text("quantity > 0")),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_code: Mapped[str] = mapped_column(String(80), nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    purchase_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0, server_default="0")
    expiry_source: Mapped[str] = mapped_column(String(24), nullable=False, default="manual", server_default="manual")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    medicine: Mapped[Medicine] = relationship(back_populates="batches")
    sales: Mapped[list["Sale"]] = relationship(back_populates="batch")
    prediction: Mapped["Prediction | None"] = relationship(
        back_populates="batch", cascade="all, delete-orphan", uselist=False
    )


class Sale(Base):
    __tablename__ = "sales"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_sales_quantity_pos"),
        CheckConstraint(
            "expiry_status IS NULL OR expiry_status IN ('on_or_after_sale', 'before_sale', 'missing')",
            name="ck_sales_expiry_status",
        ),
        Index("ix_sales_date_id", text("sale_date DESC"), text("id DESC")),
        Index("ix_sales_med_date", "medicine_id", "sale_date"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_row_number: Mapped[int | None] = mapped_column(Integer, unique=True)
    invoice_number: Mapped[str | None] = mapped_column(String(32), index=True)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False)
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("batches.id", ondelete="SET NULL"), nullable=True, index=True)
    sale_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today, server_default=func.current_date())
    sale_time: Mapped[time | None] = mapped_column(Time)
    quantity: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(32))
    unit_price_egp: Mapped[float | None] = mapped_column(Numeric(12, 2))
    total_price_egp: Mapped[float | None] = mapped_column(Numeric(14, 2))
    unit_price_idr: Mapped[float | None] = mapped_column(Numeric(14, 2))
    total_price_idr: Mapped[float | None] = mapped_column(Numeric(16, 2))
    days_to_expiry_at_sale: Mapped[int | None] = mapped_column(Integer)
    expiry_status: Mapped[str | None] = mapped_column(String(24))
    category_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    batch_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    price_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")

    medicine: Mapped[Medicine] = relationship(back_populates="sales")
    batch: Mapped[Batch | None] = relationship(back_populates="sales")


class StockMovement(Base):
    __tablename__ = "stock_movements"
    __table_args__ = (
        CheckConstraint(
            "transaction_group IN ('Sale', 'Transfer', 'Purchase', 'Stock count', "
            "'Stock count import', 'Product data import', 'Product master entry', 'Return')",
            name="ck_stock_tx_group",
        ),
        CheckConstraint("stock_in >= 0", name="ck_stock_in_nonneg"),
        CheckConstraint("stock_out >= 0", name="ck_stock_out_nonneg"),
        Index("ix_stock_med_wh_dt", "medicine_id", "warehouse_id", "movement_date", "movement_time", "id"),
        Index("ix_stock_date_group", "movement_date", "transaction_group"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_row_number: Mapped[int | None] = mapped_column(Integer, unique=True)
    movement_date: Mapped[date] = mapped_column(Date, nullable=False)
    movement_time: Mapped[time | None] = mapped_column(Time)
    warehouse_id: Mapped[int] = mapped_column(ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False)
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True, index=True)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False)
    document_number: Mapped[str | None] = mapped_column(String(64), index=True)
    transaction_type: Mapped[str] = mapped_column(String(64), nullable=False)
    transaction_group: Mapped[str] = mapped_column(String(32), nullable=False)
    drug_type: Mapped[str | None] = mapped_column(String(24))
    stock_status: Mapped[str | None] = mapped_column(String(16))
    unit: Mapped[str | None] = mapped_column(String(32))
    initial_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    stock_in: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    stock_out: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    remaining_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    category_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    negative_stock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    balance_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")

    warehouse: Mapped[Warehouse] = relationship(back_populates="stock_movements")
    supplier: Mapped[Supplier | None] = relationship(back_populates="stock_movements")
    medicine: Mapped[Medicine] = relationship(back_populates="stock_movements")


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        CheckConstraint("risk_level IN ('expired', 'high', 'medium', 'low', 'none')", name="ck_predictions_risk_level"),
        Index("ix_predictions_risk_egp", "risk_level", text("egp_at_risk DESC")),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("batches.id", ondelete="CASCADE"), nullable=False, unique=True)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    days_to_expiry: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_daily_demand: Mapped[float] = mapped_column(Numeric(12, 4), nullable=False)
    forecast_demand_until_expiry: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0, server_default="0")
    predicted_unsold: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_unsold_pessimistic: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    egp_at_risk: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    egp_at_risk_pessimistic: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0, server_default="0")
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    suggested_action: Mapped[str] = mapped_column(String(200), nullable=False)
    model_source: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    batch: Mapped[Batch] = relationship(back_populates="prediction")
