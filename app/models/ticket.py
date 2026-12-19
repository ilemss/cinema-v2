from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, Numeric, String, func, text
from sqlalchemy.orm import relationship

from app.database import Base


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (
        CheckConstraint("seat_number > 0", name="ck_tickets_seat_number"),
        CheckConstraint("final_price >= 0", name="ck_tickets_final_price"),
        CheckConstraint("discount_type IN ('none', 'student', 'child', 'pensioner')", name="ck_tickets_discount_type"),
        CheckConstraint("status IN ('booked', 'paid', 'cancelled')", name="ck_tickets_status"),
        Index(
            "uq_active_ticket_session_seat",
            "session_id",
            "seat_number",
            unique=True,
            postgresql_where=text("status != 'cancelled'"),
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="RESTRICT"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    seat_number = Column(Integer, nullable=False)
    discount_type = Column(String(20), nullable=False, default="none")
    final_price = Column(Numeric(10, 2), nullable=False)
    status = Column(String(20), nullable=False, default="booked", index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    session = relationship("Session", back_populates="tickets")
    user = relationship("User", back_populates="tickets")
