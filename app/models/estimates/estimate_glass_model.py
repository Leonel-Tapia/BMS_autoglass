# /app/models/estimates/estimate_glass_model.py
# NUEVO: 2026-12-27 - Punto 3: multiples vidrios en Estimate
from sqlalchemy import Column, Integer, String, ForeignKey, Boolean, TIMESTAMP
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database.database import Base


class EstimateGlass(Base):
    __tablename__ = "estimate_glasses"

    id = Column(Integer, primary_key=True, index=True)
    estimate_id = Column(Integer, ForeignKey("estimates.id", ondelete="CASCADE"), nullable=False, index=True)

    # Posicion del vidrio (WINDSHIELD default, Front Left, Back Window Heater, etc.)
    position = Column(String(50), nullable=True)

    # Identificacion del vidrio
    nags_code = Column(String(50), nullable=True)
    description = Column(String(255), nullable=True)
    glass_type = Column(String(50), nullable=True)
    origin = Column(String(50), nullable=True)  # OEM / Aftermarket / Recycled

    # Cantidad y revision
    quantity = Column(Integer, default=1)
    reviewed = Column(Boolean, default=False)

    # Auditoria
    created_at = Column(TIMESTAMP, server_default=func.now(), nullable=False)
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relacion con Estimate (backref agrega Estimate.glasses dinamicamente)
    estimate = relationship("Estimate", backref="glasses")

    def __repr__(self):
        return f"<EstimateGlass(id={self.id}, estimate_id={self.estimate_id}, position={self.position})>"
