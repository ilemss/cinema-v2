# Cinema API

REST API для кинотеатра на FastAPI: управление фильмами, расписанием сеансов, бронированием мест с расчётом цены, загрузкой постеров в S3 и подтягиванием рейтинга фильмов из OMDb API.

## Возможности

* Слоистая архитектура: `api/v1` → `services` → `repositories` → `models` (PostgreSQL).
* Асинхронный стек (`async/await`, SQLAlchemy 2.0 `AsyncSession`, `asyncpg`, `httpx.AsyncClient`; синхронный `boto3` вынесен в пул потоков через `asyncio.to_thread`).
* Полный CRUD (`GET`, `POST`, `PUT`, `DELETE`) для сущностей `User`, `Movie`, `Session`, `Ticket` с пагинацией и фильтрами в списочных запросах.
* Аутентификация на JWT (`HS256`), хеширование паролей через `bcrypt`, ротация и отзыв `refresh`-токенов, `CORSMiddleware`.
* Кастомные исключения (`ErrorCode`, `AppException`), единый JSON-формат ошибок и логирование всех запросов с `X-Request-ID`.
* Внешний OMDb API через паттерн `Adapter` (`MovieRatingProvider` → `OmdbRatingAdapter`).
* S3-хранилище постеров через паттерн `Adapter` (`FileStorage` → `S3Storage`): проверка типа файла по магическим байтам (PNG/JPEG/GIF), лимит 5 МБ, хранение ключа в БД, выдача временных подписанных ссылок (presigned URL).
* Полный стек в Docker Compose: PostgreSQL 16 + S3 (`pgsty/silo`) + FastAPI с миграциями Alembic.

## Структура проекта

```text
cinema-v2/
├── alembic/
│   ├── env.py
│   └── versions/
│       └── 0001_initial.py
├── app/
│   ├── adapters/
│   │   ├── file_storage.py
│   │   ├── movie_rating.py
│   │   ├── omdb_adapter.py
│   │   ├── s3_client.py
│   │   └── s3_storage.py
│   ├── api/v1/
│   │   ├── auth.py
│   │   ├── movies.py
│   │   ├── sessions.py
│   │   ├── tickets.py
│   │   └── users.py
│   ├── core/
│   │   ├── config.py
│   │   ├── error_handlers.py
│   │   ├── exceptions.py
│   │   ├── logging.py
│   │   ├── middleware.py
│   │   └── security.py
│   ├── models/
│   ├── repositories/
│   ├── schemas/
│   ├── services/
│   ├── database.py
│   ├── dependencies.py
│   └── main.py
├── scripts/
│   └── check_s3.py
├── tests/
├── .env.example
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── pytest.ini
└── requirements.txt
```

## Переменные окружения

Скопируйте `.env.example` в `.env` и при необходимости поменяйте значения:

```bash
cp .env.example .env
```

Для работы живого запроса рейтинга получите бесплатный ключ на [omdbapi.com](https://www.omdbapi.com/apikey.aspx) и впишите его в `OMDB_API_KEY` внутри `.env`.

## Запуск через Docker Compose

Поднимает PostgreSQL, S3 (`pgsty/silo`), прогоняет миграции Alembic и запускает API:

```bash
docker compose up --build
```

Если порт `8000` уже занят локально, можно указать другой:

```bash
API_PORT=8001 docker compose up --build
```

После запуска доступны:
* Swagger UI: `http://localhost:8000/docs`
* Healthcheck: `http://localhost:8000/health`
* Консоль S3: `http://localhost:9001` (логин `S3_ACCESS_KEY` и пароль `S3_SECRET_KEY` из `.env`; в `.env.example` пароль нужно поменять с `change-me` перед запуском)

## Локальный запуск без Docker (для разработки)

Нужны запущенные PostgreSQL и S3, прописанные в `.env`:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
python -m scripts.check_s3
uvicorn app.main:app --reload
```

## Запуск тестов

Тесты проверяют бизнес-логику сервисов с моками репозиториев и адаптеров (живые БД и S3 не нужны):

```bash
pytest -v
```

## Правила расчёта стоимости билета

Итоговая цена считается на сервере в `TicketService`:
1. Если сеанс проходит в выходной день (суббота или воскресенье), базовая цена умножается на `1.20` (`+20%`).
2. Затем применяется скидка по типу льготы (`discount_type`):
   * `none` — `0%`
   * `student` — `-20%`
   * `pensioner` — `-30%`
   * `child` — `-50%`

Место проверяется на вхождение в диапазон `1..total_seats` и на занятость под блокировкой `FOR UPDATE` (плюс частичный уникальный индекс в PostgreSQL для неотменённых билетов). После перевода билета в статус `cancelled` место снова свободно.

## Эндпоинты API

| Метод | Путь | Авторизация | Описание |
| --- | --- | --- | --- |
| `GET` | `/health` | нет | Проверка работы сервера |
| `POST` | `/v1/auth/register` | нет | Регистрация пользователя |
| `POST` | `/v1/auth/login` | нет | Вход (OAuth2 form-data), выдаёт `access_token` и `refresh_token` |
| `POST` | `/v1/auth/refresh` | нет | Обновление пары токенов с ротацией `refresh_token` |
| `POST` | `/v1/auth/logout` | JWT | Отзыв `refresh_token` |
| `GET` | `/v1/auth/me` | JWT | Данные текущего пользователя |
| `GET` | `/v1/users/` | JWT | Список пользователей (`page`, `size`, `search`) |
| `GET` | `/v1/users/{user_id}` | JWT | Пользователь по id |
| `POST` | `/v1/users/` | JWT | Создать пользователя |
| `PUT` | `/v1/users/{user_id}` | JWT (свой профиль) | Обновить профиль |
| `DELETE` | `/v1/users/{user_id}` | JWT (свой профиль) | Удалить профиль |
| `GET` | `/v1/movies/` | нет | Список фильмов (`page`, `size`, `search`, `genre`, `year_from`, `year_to`, `min_rating`) |
| `GET` | `/v1/movies/{movie_id}` | нет | Фильм по id |
| `POST` | `/v1/movies/` | JWT | Создать фильм (опционально `fetch_rating: true`) |
| `PUT` | `/v1/movies/{movie_id}` | JWT | Обновить фильм |
| `DELETE` | `/v1/movies/{movie_id}` | JWT | Удалить фильм |
| `POST` | `/v1/movies/{movie_id}/rating` | JWT | Подтянуть рейтинг фильма из OMDb API |
| `POST` | `/v1/movies/{movie_id}/poster` | JWT | Загрузить постер (PNG/JPEG/GIF до 5 МБ) в S3 |
| `GET` | `/v1/movies/{movie_id}/poster` | нет | Получить временную подписанную ссылку на постер |
| `DELETE` | `/v1/movies/{movie_id}/poster` | JWT | Удалить постер из S3 |
| `GET` | `/v1/sessions/` | нет | Список сеансов (`page`, `size`, `movie_id`, `hall_number`, `date_from`, `date_to`, `max_price`) |
| `GET` | `/v1/sessions/{session_id}` | нет | Сеанс по id |
| `GET` | `/v1/sessions/{session_id}/seats` | нет | Занятые и свободные места сеанса |
| `POST` | `/v1/sessions/` | JWT | Создать сеанс (с проверкой пересечений в зале) |
| `PUT` | `/v1/sessions/{session_id}` | JWT | Обновить сеанс |
| `DELETE` | `/v1/sessions/{session_id}` | JWT | Удалить сеанс (если нет активных билетов) |
| `GET` | `/v1/tickets/` | JWT (свои билеты) | Список своих билетов (`page`, `size`, `session_id`, `status`, `discount_type`) |
| `GET` | `/v1/tickets/{ticket_id}` | JWT (свой билет) | Свой билет по id |
| `POST` | `/v1/tickets/` | JWT | Забронировать место на сеанс |
| `PUT` | `/v1/tickets/{ticket_id}` | JWT (свой билет) | Изменить место, льготу или статус (`booked`/`paid`/`cancelled`) |
| `DELETE` | `/v1/tickets/{ticket_id}` | JWT (свой билет) | Удалить билет |

## Единый формат ошибок

Все ошибки API (включая валидацию Pydantic, 404, конфликты БД и 500) возвращаются в одном формате:

```json
{
  "error": {
    "code": "SEAT_ALREADY_TAKEN",
    "message": "Место 5 на сеанс 1 уже занято",
    "field": "seat_number",
    "details": {
      "session_id": 1,
      "seat_number": 5
    }
  }
}
```

## Примеры запросов

Регистрация и вход:

```bash
curl -X POST http://localhost:8000/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"ivan","email":"ivan@example.com","password":"password123"}'

curl -X POST http://localhost:8000/v1/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=ivan&password=password123"
```

Обновление access-токена по refresh-токену:

```bash
curl -X POST http://localhost:8000/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"<REFRESH_TOKEN>"}'
```

Создание фильма, загрузка постера и запрос рейтинга из OMDb:

```bash
curl -X POST http://localhost:8000/v1/movies/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Inception","description":"Sci-fi thriller","genre":"Sci-Fi","release_year":2010,"duration_minutes":148}'

curl -X POST http://localhost:8000/v1/movies/1/poster \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -F "file=@poster.png"

curl -X POST http://localhost:8000/v1/movies/1/rating \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

Создание сеанса и бронирование билета со студенческой льготой:

```bash
curl -X POST http://localhost:8000/v1/sessions/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"movie_id":1,"hall_number":1,"start_time":"2026-12-26T18:00:00Z","base_price":"500.00","total_seats":40}'

curl -X POST http://localhost:8000/v1/tickets/ \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"session_id":1,"seat_number":10,"discount_type":"student"}'

curl http://localhost:8000/v1/sessions/1/seats
```
