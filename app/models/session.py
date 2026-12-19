from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Integer, Numeric
from sqlalchemy.orm import relationship

from app.database import Base


class Session(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint("hall_number > 0", name="ck_sessions_hall_number"),
        CheckConstraint("base_price > 0", name="ck_sessions_base_price"),
        CheckConstraint("total_seats > 0", name="ck_sessions_total_seats"),
    )

    id = Column(Integer, primary_key=True, index=True)
    movie_id = Column(Integer, ForeignKey("movies.id", ondelete="CASCADE"), nullable=False, index=True)
    hall_number = Column(Integer, nullable=False, index=True)
    start_time = Column(DateTime(timezone=True), nullable=False, index=True)
    base_price = Column(Numeric(10, 2), nullable=False)
    total_seats = Column(Integer, nullable=False)

    movie = relationship("Movie", back_populates="sessions")
    tickets = relationship("Ticket", back_populates="session")
