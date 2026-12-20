from decimal import Decimal, InvalidOperation

import httpx

from app.adapters.movie_rating import MovieRatingNotFound, MovieRatingProvider, RatingInfo, RatingProviderError


class OmdbRatingAdapter(MovieRatingProvider):
    def __init__(self, api_key: str, base_url: str, timeout: float = 5.0) -> None:
        self._api_key = api_key
        self._base_url = base_url
        self._timeout = timeout

    async def get_rating(
        self,
        title: str,
        year: int | None = None,
        imdb_id: str | None = None,
    ) -> RatingInfo:
        if not self._api_key or self._api_key == "your-omdb-api-key":
            raise RatingProviderError("Не задан ключ OMDB_API_KEY")

        params: dict[str, str] = {"apikey": self._api_key}
        if imdb_id:
            params["i"] = imdb_id
        else:
            params["t"] = title
            if year is not None:
                params["y"] = str(year)

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(self._base_url, params=params)
        except httpx.HTTPError as e:
            raise RatingProviderError("Не удалось подключиться к OMDb API") from e

        if response.status_code != 200:
            raise RatingProviderError(f"OMDb API вернул статус {response.status_code}")

        try:
            data = response.json()
        except ValueError as e:
            raise RatingProviderError("Некорректный ответ от OMDb API") from e
        if data.get("Response") != "True":
            error_text = str(data.get("Error", "Ошибка OMDb API"))
            if "not found" in error_text.lower():
                raise MovieRatingNotFound(title)
            raise RatingProviderError(error_text)

        raw_rating = data.get("imdbRating")
        if not raw_rating or raw_rating == "N/A":
            raise MovieRatingNotFound(title)

        try:
            rating = Decimal(str(raw_rating)).quantize(Decimal("0.1"))
        except InvalidOperation as e:
            raise RatingProviderError("Некорректный формат рейтинга от OMDb API") from e

        return RatingInfo(imdb_id=data.get("imdbID") or imdb_id, imdb_rating=rating)
