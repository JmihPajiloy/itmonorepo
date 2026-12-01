# Лабораторная работа № 4 по ПАСЗИ

[Команды](Makefile) · [Задание](task/) · [Отчёт](report/) · [Решение и результаты](artifacts/) · [Сценарий показа](#сценарий-показа)

**Шибаев Иван Дмитриевич, Малышев Григорий Игоревич, N3352, 2026 год.**

Тема: «Регистрация пользователя и модели разграничения доступа».
**Вариант 2 — дискреционная модель (DAC).** Исходное задание: [task.pdf](task/task.pdf), 4 страницы.

## Результат

- [report.pdf](report/report.pdf) — отчёт; [report.typ](report/report.typ) — редактируемый исходник Typst.
- `paszi-lab4-variant2.zip` — архив проекта для сдачи без локальных секретов и окружений.
- React + TypeScript + Vite, FastAPI, PostgreSQL 18, SQLAlchemy, Alembic.
- Регистрация, вход, создание/чтение/изменение/удаление ресурсов, выдача и отзыв отдельных прав владельцем.
- [screenshots/](artifacts/screenshots/) — реальные снимки работающего приложения и ветки Git в WebStorm.
- [verification/pytest.xml](artifacts/verification/pytest.xml) — результат pytest на PostgreSQL; [verification/ui.json](artifacts/verification/ui.json) — браузерная проверка.

## Быстрый запуск

**На macOS:** откройте папку `subjects/paszi/lab4/artifacts` в Finder и дважды щёлкните **[start.command](artifacts/start.command)**. Скрипт при необходимости откроет установленный Docker Desktop, дождётся его готовности, подготовит конфигурацию, поднимет приложение и откроет страницу регистрации в браузере. При первом запуске нужен интернет для загрузки образов и зависимостей. Понадобятся установленный Docker Desktop и Python 3.

Через терминал:

```sh
cd subjects/paszi/lab4
./artifacts/start.sh
```

Скрипт работает и при вызове по полному пути из другой папки. `./artifacts/start.sh --no-browser` запускает стенд без открытия браузера. Можно также использовать `make start`.

После появления «Готово!» окно терминала можно закрыть. Остановка — двойным щелчком по **[stop.command](artifacts/stop.command)** либо командой `./artifacts/start.sh --stop`. Пользователи и документы сохраняются, повторный запуск открывает ту же БД.

## Запуск через Docker Compose

Требуются Docker Engine с Compose v2+ (или Docker Desktop), Python 3 для создания локальной конфигурации. Node.js и Python для backend на хосте не нужны: приложение собирается внутри контейнеров.

Из папки работы:

```sh
cd subjects/paszi/lab4
make up
```

`make up` подготовит `.env` при первом запуске и дождётся готовности контейнеров.

Открыть **http://127.0.0.1:8084/register**. Вход: http://127.0.0.1:8084/login.
Новая БД пуста, встроенных учётных записей нет. Пользователи создаются через форму или API.
При первом запуске backend автоматически выполняет `alembic upgrade head`. Готовность БД проверяется до запуска backend, готовность backend — до запуска frontend.

```sh
docker compose --env-file .env -f artifacts/docker-compose.yml ps
make logs
make down
```

`down` сохраняет именованный том PostgreSQL. Не добавляйте `-v`, если нужно сохранить созданные данные. Публикуется только frontend на loopback; backend и БД доступны внутри сети Compose.

## Конфигурация

[.env.example](artifacts/.env.example) содержит имена переменных и учебные образцы. `make env` создаёт `.env` со случайными паролем БД и ключом подписи, правами файла 0600 и никогда не перезаписывает существующий файл. `.env` исключён из Git и архива. При ручном заполнении пароль в DATABASE_URL должен совпадать с POSTGRES_PASSWORD; специальные символы в URL требуют URL-кодирования.

| Переменная | Значение / назначение |
| --- | --- |
| DATABASE_URL | PostgreSQL URL с драйвером psycopg, узел `db` в Compose |
| POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB | Начальная учётная запись и БД контейнера PostgreSQL |
| HASH_SCHEME | `argon2id`; другие алгоритмы конфигурация отклоняет |
| SECRET_KEY | Случайный ключ HS256, минимум 32 символа |
| APP_ENV | `development`, `test` или `production`; само по себе не включает TLS |
| PORT | Внутренний порт backend, по умолчанию 8000 |
| FRONTEND_PORT | Порт на хосте, по умолчанию 8084 |
| ARGON2_TIME_COST | 3 прохода |
| ARGON2_MEMORY_COST | 65536 КиБ |
| ARGON2_PARALLELISM | 4 |
| TOKEN_TTL_MINUTES | 30 минут |

Переменные POSTGRES_* применяются образом PostgreSQL при инициализации нового тома. Изменение `.env` не меняет пароль уже созданной роли в существующей БД.

## Структура проекта

Код приложения и конфигурация стенда находятся в `artifacts/`.

```text
artifacts/
  backend/
    app/                     FastAPI, схемы, ORM, вход, проверка DAC, JSON-логи
    migrations/              Alembic: users, resources, resource_permissions, auth_sessions
    tests/                   pytest на настоящем PostgreSQL
    requirements*.txt        закреплённые прямые зависимости
    constraints.txt          закреплённые транзитивные зависимости backend
    Dockerfile               отдельные стадии runtime и test
  frontend/
    src/main.ts              точка входа
    src/App.tsx              маршруты и сеанс
    src/components/          формы, рабочая область и компоненты shadcn/ui в ui/
    src/api/                 типизированные запросы к FastAPI
    scripts/screenshots.mjs  браузерный сценарий и реальные скриншоты
    package-lock.json        точные зависимости npm
    Dockerfile               сборка Vite и раздача Nginx
  docker-compose.yml         frontend, backend, db; tests — по профилю test
  start.command / start.sh   запуск приложения и открытие браузера
  stop.command              остановка с сохранением данных
  scripts/                   создание .env, проверка материалов, архив
  screenshots/               общие и крупные снимки интерфейса; ветка Git
  verification/              JUnit XML, JSON проверок, безопасные логи и сведения о БД
report/
  report.typ / report.pdf  отчёт на основе сохранённых результатов
```

## Модель доступа

Ресурс имеет неизменяемого через API владельца `resources.owner_id`. Связь `resource_permissions` содержит составной первичный ключ `(user_id, resource_id)` и три независимых флага: `can_read`, `can_update`, `can_delete`.

- Владелец всегда может читать, изменять и удалять свой ресурс, выдавать и отзывать права.
- Другой пользователь выполняет операцию, только если соответствующий флаг установлен.
- Отсутствующая запись или `false` означают запрет.
- Чтение не предоставляет изменение или удаление. Изменение и удаление не предоставляют чтение.
- Даже все три выданных права не позволяют управлять правами других участников.
- PUT полностью заменяет набор прав; пропущенные флаги становятся `false`. DELETE удаляет назначение.
- При каждом запросе backend читает актуальные права из БД, поэтому отзыв действует и для ранее выданного JWT.

Список ресурсов содержит только метаданные собственных объектов и объектов хотя бы с одним выданным правом. Название и ID считаются метаданными; содержимое выдаётся только отдельным GET с проверкой чтения. Прямой запрос известного ID также проходит проверку. Несуществующий ID даёт 404, существующий без права — 403.

## API

JSON передаётся с `Content-Type: application/json`. Браузер передаёт HttpOnly cookies автоматически. Для curl и других клиентов используй `POST /api/login?transport=bearer`, затем `Authorization: Bearer <access_token>` для защищённых методов.

| Метод | Путь | Назначение и успешный статус |
| --- | --- | --- |
| POST | /api/register | Регистрация `{login, password}`, 201 |
| POST | /api/login | Вход `{login, password}`, HttpOnly cookies и сведения пользователя, 200 |
| POST | /api/auth/refresh | Обновление access cookie, 204 |
| POST | /api/auth/logout | Отзыв сеанса и очистка cookies, 204 |
| GET | /api/me | Текущая учётная запись, 200 |
| GET | /api/health | Проверка подключения к БД, 200 |
| GET | /api/resources | Список доступных метаданных без содержимого, 200 |
| POST | /api/resources | Создание `{title, content}`, владелец определяется из JWT, 201 |
| GET | /api/resources/{id} | Чтение с `can_read`, 200 |
| PATCH | /api/resources/{id} | Замена `{title, content}` с `can_update`, 200 |
| DELETE | /api/resources/{id} | Удаление с `can_delete`, 204 |
| GET | /api/resources/{id}/permissions | Список назначений; только владелец, 200 |
| PUT | /api/resources/{id}/permissions/{login} | Выдача/замена `{can_read, can_update, can_delete}`; только владелец, 200 |
| DELETE | /api/resources/{id}/permissions/{login} | Отзыв назначения; только владелец, 204 |

Ответ ошибки содержит `message`. Статусы: 422 — валидация, 409 — занятый логин или назначение самому владельцу, 401 — нет действительного сеанса, 403 — нет права, 404 — ресурс или получатель отсутствует, 503 — ошибка обращения к БД.

Логин: 3–32 символа из `A-Z a-z 0-9 . _ -`, регистр значим. Пароль: 8–128 символов, заглавная и строчная латинские буквы, цифра, хотя бы один ASCII-знак пунктуации (включая `_`). Название ресурса: 1–100 символов, содержимое: 1–10000; строки из пробелов отклоняются. Неописанные поля, включая попытку передать `owner_id`, отклоняются.

### curl: владелец, получатель и посторонний

Команды рассчитаны на новую БД и используют **публичный учебный пароль**, а не локальные секреты. Для извлечения значений нужен Python 3. В повторном запуске используйте новые логины либо войдите в существующие записи.

```sh
BASE=http://127.0.0.1:8084
for LOGIN in owner reader outsider; do
  curl -sS "$BASE/api/register" -H 'Content-Type: application/json' \
    -d "{\"login\":\"$LOGIN\",\"password\":\"Lab4-DemoPass1!\"}"
done

OWNER_TOKEN=$(curl -sS "$BASE/api/login?transport=bearer" -H 'Content-Type: application/json' \
  -d '{"login":"owner","password":"Lab4-DemoPass1!"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
READER_TOKEN=$(curl -sS "$BASE/api/login?transport=bearer" -H 'Content-Type: application/json' \
  -d '{"login":"reader","password":"Lab4-DemoPass1!"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
OUTSIDER_TOKEN=$(curl -sS "$BASE/api/login?transport=bearer" -H 'Content-Type: application/json' \
  -d '{"login":"outsider","password":"Lab4-DemoPass1!"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

RESOURCE_ID=$(curl -sS "$BASE/api/resources" \
  -H "Authorization: Bearer $OWNER_TOKEN" -H 'Content-Type: application/json' \
  -d '{"title":"План работы","content":"Вариант 2"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')

curl -i -X PUT "$BASE/api/resources/$RESOURCE_ID/permissions/reader" \
  -H "Authorization: Bearer $OWNER_TOKEN" -H 'Content-Type: application/json' \
  -d '{"can_read":true,"can_update":false,"can_delete":false}'
# 200: получатель читает; 403: посторонний не читает
curl -i "$BASE/api/resources/$RESOURCE_ID" -H "Authorization: Bearer $READER_TOKEN"
curl -i "$BASE/api/resources/$RESOURCE_ID" -H "Authorization: Bearer $OUTSIDER_TOKEN"
# 403: одного чтения недостаточно для изменения
curl -i -X PATCH "$BASE/api/resources/$RESOURCE_ID" \
  -H "Authorization: Bearer $READER_TOKEN" -H 'Content-Type: application/json' \
  -d '{"title":"Изменение","content":"Новая версия"}'
# 204: отзыв; затем 403 с тем же токеном получателя
curl -i -X DELETE "$BASE/api/resources/$RESOURCE_ID/permissions/reader" \
  -H "Authorization: Bearer $OWNER_TOKEN"
curl -i "$BASE/api/resources/$RESOURCE_ID" -H "Authorization: Bearer $READER_TOKEN"
```

## Проверки и демонстрация через UI

```sh
make check                       # pytest в отдельной случайной схеме PostgreSQL
```

Из корня монорепозитория: `make check SUBJECT=paszi LAB=lab4`.
Тесты применяют настоящие миграции, проверяют совпадение ORM и схемы, выполняют откат и повторное применение миграции. Данные приложения не очищаются: после тестов удаляется только созданная тестовая схема. Для её создания требуется право CREATE на текущую БД.

Проверяются регистрация и хэш с солью, валидация, конфликт и гонка логинов, вход и JWT, разрешённые/запрещённые операции, независимость прав, выдача только владельцем, отзыв, каскадное удаление и отсутствие секретов в логах. Фактическое число проверок хранится в JUnit XML и [summary.json](artifacts/verification/summary.json).

Вручную: зарегистрировать три учётные записи; войти владельцем, создать документ, ввести логин напарника и выдать только чтение. Выйти и войти напарником, открыть документ и попытаться сохранить изменение. Под третьим пользователем ввести известный ID и нажать «Прочитать». Отозвать право владельцем и повторить чтение напарником. Для параллельного входа под разными пользователями используй отдельные профили браузера или изолированные контексты: вкладки одного профиля используют общие cookies.

Для локальной работы с frontend нужен Node.js 22.16+. `npm ci` устанавливает зависимости из lock-файла, а `npm run lint` проверяет отступы в JavaScript, TypeScript и JSX. Автоисправление запускается командой `npm run lint -- --fix`.

Для повторения автоматической проверки интерфейса также нужен установленный Google Chrome:

```sh
cd artifacts/frontend
npm ci
npm run lint
npm run build
npm run shots
```

Сценарий создаёт три новые учебные записи с уникальными логинами, сохраняет статусы HTTP, проверяет содержимое и отказ после отзыва, отсутствие ошибок браузера и горизонтальной прокрутки на экране 390 px. Затем восстанавливает право чтения для демонстрации. Последние логины и ID — в `artifacts/verification/ui.json`, пароль этих **тестовых** записей — `Lab4-DemoPass1!`. Скрипт не удаляет ранее созданные записи. Крупные снимки 12–16 сняты непосредственно с элементов/областей интерфейса для читаемости отчёта. Снимок 11 — настоящее меню веток WebStorm; текущая ветка `main`, Git не изменялся.

## Безопасность: что сделано

- Argon2id, отдельная случайная соль 16 байт на пароль, хэш 32 байта, параметры из конфигурации. В БД сохраняется только кодированная строка хэша.
- Уникальное ограничение PostgreSQL на логин; перехват конфликта после INSERT обеспечивает 409 и при одновременной регистрации.
- Серверная валидация и запрет лишних полей; пароль представлен SecretStr. Ответ 422 не содержит исходный `input` Pydantic.
- Аутентификация по подписанному JWT HS256 с обязательными sub/iat/exp, issuer и audience; срок действия 30 минут. Поддельный и истёкший токены отклоняются.
- Пароли, хэши, JWT, заголовки и тела запросов не логируются. События приложения — JSON с INFO/ERROR. Ошибка БД возвращается без текста SQL и параметров.
- Все операции с ресурсами проверяются на backend; владельца нельзя передать/изменить через API. Права не копируются в JWT.
- Запросы ORM параметризованы. Первичные и внешние ключи защищают целостность назначений; удаление ресурса удаляет его права.
- Access JWT и случайный refresh-токен хранятся в HttpOnly cookies с SameSite=Strict. В базе хранится SHA-256 хэш refresh-токена, срок сеанса — 7 дней. В production cookie также имеют флаг Secure. React выводит пользовательский текст без HTML-интерпретации; Nginx добавляет CSP и nosniff.
- Backend запускается непривилегированным пользователем контейнера. БД и backend не публикуют порт на хост; frontend слушает только 127.0.0.1.

### Ограничения учебного прототипа

Локальный запуск использует HTTP; для сетевого развёртывания нужны HTTPS и отдельная конфигурация доступа. Нет подтверждения почты, восстановления/смены пароля, MFA, ограничения частоты запросов, пагинации, защиты от перебора и централизованного неизменяемого аудита. Начальная роль PostgreSQL, создаваемая официальным образом, имеет административные права: для эксплуатации её нужно разделить с ролью приложения.

Выход отзывает браузерный сеанс в БД. Bearer-токен, полученный отдельно через API, действителен до истечения срока. После перезагрузки фронтенд вызывает `GET /api/me` и при необходимости обновляет access cookie через `POST /api/auth/refresh`. Отзыв права запрещает следующие запросы, но не стирает уже прочитанную копию из памяти пользователя. Пользователь с правом удаления может окончательно удалить ресурс; UI запрашивает подтверждение, а API выполняет авторизованный DELETE напрямую. Управление владельцем и передача права дальнейшего делегирования не реализованы.

## Отчёт и архив

Для сборки нужен CLI Typst 0.14+ с пакетом `modern-g7-32:0.2.0` и шрифты Times New Roman, Courier New. Используется [титульный лист ПАСЗИ](../title-page.typ).

```sh
make report
make archive
```

Из корня: `make report SUBJECT=paszi LAB=lab4`. Перед сборкой проверяются SHA-256 исходного задания, JUnit XML, результаты UI, логи и 16 изображений; это не заменяет запуск `make check` после изменения логики. В архив включён общий титульный шаблон с сохранением структуры путей; после распаковки запускать команды из `paszi-lab4/subjects/paszi/lab4`.

Для визуальной проверки PDF использован PyMuPDF 1.26.5 в локальном `.venv`; он не требуется для приложения или обычной сборки Typst. Исходное задание сохранено без изменений. Фактические эксперименты выполнены на локальном контейнерном стенде, не на внешнем сервере.

## Сценарий показа

1. Из папки работы запустите `make run`. В браузере откройте форму регистрации.
2. Создайте тестовые учётные записи и документ. Выдайте второй учётной записи право чтения и проверьте доступ, затем отзовите право и повторите проверку. Для сверки откройте [протокол UI](artifacts/verification/ui.json). Остановить стенд можно через `make stop`.
