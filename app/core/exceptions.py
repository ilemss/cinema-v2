from enum import Enum
from typing import Any


class ErrorCode(str, Enum):
    VALIDATION_ERROR = "VALIDATION_ERROR"
    NOT_FOUND = "NOT_FOUND"
    HTTP_ERROR = "HTTP_ERROR"
    CONFLICT = "CONFLICT"
    INTERNAL_SERVER_ERROR = "INTERNAL_SERVER_ERROR"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    INVALID_TOKEN = "INVALID_TOKEN"
    USER_NOT_FOUND = "USER_NOT_FOUND"
    USER_ALREADY_EXISTS = "USER_ALREADY_EXISTS"
    MOVIE_NOT_FOUND = "MOVIE_NOT_FOUND"
    MOVIE_HAS_TICKETS = "MOVIE_HAS_TICKETS"
    POSTER_NOT_FOUND = "POSTER_NOT_FOUND"
    INVALID_FILE = "INVALID_FILE"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    STORAGE_UNAVAILABLE = "STORAGE_UNAVAILABLE"
    RATING_NOT_FOUND = "RATING_NOT_FOUND"
    EXTERNAL_API_ERROR = "EXTERNAL_API_ERROR"
    SESSION_NOT_FOUND = "SESSION_NOT_FOUND"
    SESSION_TIME_CONFLICT = "SESSION_TIME_CONFLICT"
    SESSION_IN_PAST = "SESSION_IN_PAST"
    SESSION_HAS_TICKETS = "SESSION_HAS_TICKETS"
    INVALID_SEAT = "INVALID_SEAT"
    TICKET_NOT_FOUND = "TICKET_NOT_FOUND"
    SEAT_ALREADY_TAKEN = "SEAT_ALREADY_TAKEN"
    INVALID_TICKET_STATUS = "INVALID_TICKET_STATUS"


class AppException(Exception):
    def __init__(
        self,
        status_code: int,
        error_code: ErrorCode,
        message: str,
        field: str | None = None,
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.message = message
        self.field = field
        self.details = details or {}
        self.headers = headers

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.error_code.value,
            "message": self.message,
            "field": self.field,
            "details": self.details,
        }


class UserNotFoundException(AppException):
    def __init__(self, user_id: int) -> None:
        super().__init__(
            status_code=404,
            error_code=ErrorCode.USER_NOT_FOUND,
            message=f"Пользователь с id {user_id} не найден",
            details={"user_id": user_id},
        )


class UserAlreadyExistsException(AppException):
    def __init__(self, field: str, value: str) -> None:
        super().__init__(
            status_code=409,
            error_code=ErrorCode.USER_ALREADY_EXISTS,
            message=f"Пользователь с таким {field} уже существует",
            field=field,
            details={field: value},
        )


class InvalidCredentialsException(AppException):
    def __init__(self) -> None:
        super().__init__(
            status_code=401,
            error_code=ErrorCode.INVALID_CREDENTIALS,
            message="Неверный логин или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )


class InvalidTokenException(AppException):
    def __init__(self, message: str = "Невалидный или просроченный токен") -> None:
        super().__init__(
            status_code=401,
            error_code=ErrorCode.INVALID_TOKEN,
            message=message,
            headers={"WWW-Authenticate": "Bearer"},
        )


class ForbiddenException(AppException):
    def __init__(self, message: str = "Нет доступа к этому ресурсу") -> None:
        super().__init__(
            status_code=403,
            error_code=ErrorCode.FORBIDDEN,
            message=message,
        )


class MovieNotFoundException(AppException):
    def __init__(self, movie_id: int) -> None:
        super().__init__(
            status_code=404,
            error_code=ErrorCode.MOVIE_NOT_FOUND,
            message=f"Фильм с id {movie_id} не найден",
            details={"movie_id": movie_id},
        )


class MovieHasTicketsException(AppException):
    def __init__(self, movie_id: int) -> None:
        super().__init__(
            status_code=409,
            error_code=ErrorCode.MOVIE_HAS_TICKETS,
            message=f"Нельзя удалить фильм {movie_id}, пока на его сеансы есть активные билеты",
            details={"movie_id": movie_id},
        )


class PosterNotFoundException(AppException):
    def __init__(self, movie_id: int) -> None:
        super().__init__(
            status_code=404,
            error_code=ErrorCode.POSTER_NOT_FOUND,
            message=f"Постер для фильма с id {movie_id} не найден",
            details={"movie_id": movie_id},
        )


class InvalidFileException(AppException):
    def __init__(self, message: str) -> None:
        super().__init__(
            status_code=400,
            error_code=ErrorCode.INVALID_FILE,
            message=message,
            field="file",
        )


class FileTooLargeException(AppException):
    def __init__(self, max_size_mb: int) -> None:
        super().__init__(
            status_code=413,
            error_code=ErrorCode.FILE_TOO_LARGE,
            message=f"Размер файла превышает {max_size_mb} МБ",
            field="file",
            details={"max_size_mb": max_size_mb},
        )


class StorageUnavailableException(AppException):
    def __init__(self, message: str = "Хранилище файлов недоступно") -> None:
        super().__init__(
            status_code=502,
            error_code=ErrorCode.STORAGE_UNAVAILABLE,
            message=message,
        )


class RatingNotFoundException(AppException):
    def __init__(self, title: str) -> None:
        super().__init__(
            status_code=404,
            error_code=ErrorCode.RATING_NOT_FOUND,
            message=f"Рейтинг для фильма '{title}' не найден",
            details={"title": title},
        )


class ExternalApiException(AppException):
    def __init__(self, message: str = "Внешний сервис рейтингов недоступен") -> None:
        super().__init__(
            status_code=502,
            error_code=ErrorCode.EXTERNAL_API_ERROR,
            message=message,
        )


class SessionNotFoundException(AppException):
    def __init__(self, session_id: int) -> None:
        super().__init__(
            status_code=404,
            error_code=ErrorCode.SESSION_NOT_FOUND,
            message=f"Сеанс с id {session_id} не найден",
            details={"session_id": session_id},
        )


class SessionTimeConflictException(AppException):
    def __init__(self, hall_number: int) -> None:
        super().__init__(
            status_code=409,
            error_code=ErrorCode.SESSION_TIME_CONFLICT,
            message=f"В зале {hall_number} уже есть сеанс на это время",
            field="start_time",
            details={"hall_number": hall_number},
        )


class SessionInPastException(AppException):
    def __init__(self, session_id: int | None = None) -> None:
        details = {"session_id": session_id} if session_id is not None else {}
        super().__init__(
            status_code=400,
            error_code=ErrorCode.SESSION_IN_PAST,
            message="Нельзя выполнить операцию для прошедшего сеанса",
            field="start_time",
            details=details,
        )


class SessionHasTicketsException(AppException):
    def __init__(self, session_id: int, message: str | None = None) -> None:
        super().__init__(
            status_code=409,
            error_code=ErrorCode.SESSION_HAS_TICKETS,
            message=message or f"Нельзя удалить сеанс {session_id}, пока есть активные билеты",
            details={"session_id": session_id},
        )


class InvalidSeatException(AppException):
    def __init__(self, seat_number: int, total_seats: int) -> None:
        super().__init__(
            status_code=400,
            error_code=ErrorCode.INVALID_SEAT,
            message=f"Место {seat_number} должно быть в диапазоне от 1 до {total_seats}",
            field="seat_number",
            details={"seat_number": seat_number, "total_seats": total_seats},
        )


class TicketNotFoundException(AppException):
    def __init__(self, ticket_id: int) -> None:
        super().__init__(
            status_code=404,
            error_code=ErrorCode.TICKET_NOT_FOUND,
            message=f"Билет с id {ticket_id} не найден",
            details={"ticket_id": ticket_id},
        )


class SeatAlreadyTakenException(AppException):
    def __init__(self, session_id: int, seat_number: int) -> None:
        super().__init__(
            status_code=409,
            error_code=ErrorCode.SEAT_ALREADY_TAKEN,
            message=f"Место {seat_number} на сеанс {session_id} уже занято",
            field="seat_number",
            details={"session_id": session_id, "seat_number": seat_number},
        )


class InvalidTicketStatusException(AppException):
    def __init__(self, message: str) -> None:
        super().__init__(
            status_code=400,
            error_code=ErrorCode.INVALID_TICKET_STATUS,
            message=message,
            field="status",
        )
