from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal


class RatingProviderError(Exception):
    pass


class MovieRatingNotFound(RatingProviderError):
    pass


@dataclass
class RatingInfo:
    imdb_id: str | None
    imdb_rating: Decimal | None


class MovieRatingProvider(ABC):
    @abstractmethod
    async def get_rating(
        self,
        title: str,
        year: int | None = None,
        imdb_id: str | None = None,
    ) -> RatingInfo:
        pass
