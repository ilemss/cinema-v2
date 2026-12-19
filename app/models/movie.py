from sqlalchemy import CheckConstraint, Column, DateTime, Integer, Numeric, String, Text, func
from sqlalchemy.orm import relationship

from app.database import Base


class Movie(Base):
    __tablename__ = "movies"
    __table_args__ = (
        CheckConstraint("release_year >= 1888", name="ck_movies_release_year"),
        CheckConstraint("duration_minutes > 0", name="ck_movies_duration_minutes"),
        CheckConstraint("imdb_rating IS NULL OR (imdb_rating >= 0 AND imdb_rating <= 10)", name="ck_movies_imdb_rating"),
    )

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False, index=True)
    description = Column(Text, nullable=True)
    genre = Column(String(100), nullable=False, index=True)
    release_year = Column(Integer, nullable=False)
    duration_minutes = Column(Integer, nullable=False)
    imdb_id = Column(String(20), nullable=True)
    imdb_rating = Column(Numeric(3, 1), nullable=True)
    poster_key = Column(String(1024), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    sessions = relationship("Session", back_populates="movie", cascade="all, delete-orphan")
