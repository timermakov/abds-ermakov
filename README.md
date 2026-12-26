# Лабораторный проект. ЭнергоСбыт

[![Labs](https://github.com/timermakov/abds-ermakov/actions/workflows/energosbyt.lab.yml/badge.svg)](https://github.com/timermakov/abds-ermakov/actions/workflows/energosbyt.lab.yml)

Backend-сервис вымышленной ЖКХ-компании «ЭнергоСбыт» для курса
«Архитектура систем обработки больших данных».
EnergoSbyt Labs: SCD 1/2/3 (лаба 1), кластер ClickHouse 3 шарда × 2 реплики
и поток из Kafka (лаба 2), оркестрация Apache Airflow (лаба 3).

## Запуск

Нужен установленный Docker с Docker Compose и Python 3 в PATH
(`python3`, на Windows достаточно установленного Python). Команды `make`
работают одинаково из Windows (PowerShell, cmd) / Linux (Bash), а генератор и скрипты сами читают `.env.local`.

| Команда | Что делает |
| --- | --- |
| `make run` | Поднимает кластер ClickHouse и Keeper, Kafka, Prometheus, Grafana и приложение |
| `make stop` | Останавливает контейнеры |
| `make gen` | Генерирует датасеты справочников и счетов в `data/` (Python stdlib) |
| `make load` | Загружает датасеты из `data/` в ClickHouse через `*_dist` |
| `make schema` | Создаёт Replicated-таблицы и Distributed-обёртки на кластере |
| `make kafka-schema` | Создаёт Kafka-таблицы и материализованные представления на ch1, ch3, ch5 |
| `make setup` | `schema` + `kafka-schema` + `gen` + `load`. Требует запущенного кластера |
| `make teardown` | Удаляет таблицы, пути в Keeper, топики и consumer groups Kafka |
| `make streamer-start` | Запускает продюсер показаний и платежей в фоне (POSIX-shell) |
| `make streamer-stop` | Останавливает продюсер |
| `make airflow-wait` | Ждёт готовности Airflow (миграции первого старта ~минута) |
| `make demo-orphan` | Подсаживает платёж-сироту в ноябрьский счёт |
| `make demo-fix` | Убирает сироту мутацией |
| `make services` | Показывает статус сервисов |
| `make rund` | Запускает сервисы без detached-режима (для отладки) |
| `make clean` | Останавливает контейнеры и удаляет volumes |

Типичный порядок работы:

```bash
make run
make airflow-wait
make setup
curl -i http://localhost:18080/ping
make streamer-start
# дашборд: http://localhost:3000 (admin/admin)
# Airflow: http://localhost:8081 (admin/admin), DAG energosbyt_billing
make streamer-stop
make teardown
make stop
```

После `make run` кластер доступен с хоста:

```bash
curl http://localhost:8123/ping
docker compose exec energosbyt_ch1 clickhouse-client \
  --query "SELECT shard_num, hostName() FROM system.clusters WHERE cluster = 'energosbyt' ORDER BY shard_num, hostName()"
# 3 шарда по 2 реплики
```

Если порт 8080 на машине занят, Kafka UI публикуется на другой порт переменной
`KAFKA_UI_PORT`, например `KAFKA_UI_PORT=8082 make run`.

## Конфигурация

Вся конфигурация живёт в одном файле — `.env.local`. Его читают Docker Compose,
приложение, генератор, продюсер и автогрейдер, поэтому проект поднимается и
проверяется «как есть», без правок кода. Захардкоженных значений в коде и compose нет.

| Переменная | Назначение |
| --- | --- |
| `APP_PORT` | Порт HTTP-сервиса (`18080`: 8080 отдан Kafka UI) |
| `APP_CLICKHOUSE_RETRIES` | Попыток подключения приложения к ClickHouse при старте |
| `APP_CLICKHOUSE_RETRY_DELAY_SEC` | Пауза между попытками |
| `APP_CLICKHOUSE_PING_TIMEOUT_SEC` | Таймаут проверки подключения |
| `CLICKHOUSE_HOST` | Адрес ClickHouse с хоста (в контейнере приложения — `energosbyt_ch1`) |
| `CLICKHOUSE_PORT` | Нативный порт ClickHouse (ch1) |
| `CLICKHOUSE_HTTP_PORT` | HTTP-порт ClickHouse (ch1) |
| `CLICKHOUSE_USER`, `CLICKHOUSE_PASSWORD` | Учётные данные ClickHouse |
| `CLICKHOUSE_DATABASE` | База данных проекта |
| `CLICKHOUSE_DEFAULT_ACCESS_MANAGEMENT` | Открывает сетевой доступ пользователю `default` |
| `KAFKA_HOST`, `KAFKA_PORT` | Адрес брокера Kafka с хоста (продюсер и автогрейдер) |
| `KAFKA_UI_PORT` | Хостовый порт Kafka UI, по умолчанию 8080 |
| `GRAFANA_HOST`, `GRAFANA_PORT`, `GRAFANA_USER`, `GRAFANA_PASSWORD` | Доступ к Grafana для проверки дашборда |
| `AIRFLOW_PORT` | Хостовый порт веб-интерфейса Airflow |
| `AIRFLOW_USER`, `AIRFLOW_PASSWORD` | Вход в Airflow (совпадает с `configs/airflow/passwords.json`) |
| `STREAMER_BATCH_SIZE`, `STREAMER_LINGER_MS` | Батчинг продюсера |
| `STREAMER_PAYMENT_FULL_RATIO`, `STREAMER_PAYMENT_PARTIAL_RATIO` | Доли полных и частичных оплат, остальное — задолженность |
| `DATASET_*` | Параметры генератора: объёмы, период, доли корректировок и замен, даты и цены версий тарифа, seed |

## Архитектура

- **Кластер** — 6 узлов ClickHouse 26.7 (`energosbyt_ch1`…`ch6`, 3 шарда по 2 реплики,
  `internal_replication = true`) и кворум из 3 ClickHouse Keeper. Топология — в
  `configs/clickhouse/remote-servers.xml`, макросы `{shard}`/`{replica}` — в
  `configs/clickhouse/macros/`. Данные всех сервисов — в `volume/` (не коммитится).
- **HTTP-сервис** — Go 1.26, `net/http`, `clickhouse-go/v2`; читает только через
  Distributed-обёртки (`_dist`, с `FINAL` для показаний). Зависимости ставятся при
  сборке образа (`go mod download`).
- **Поток** — Kafka (KRaft), топик на шард (`gauges_shardN`, `payments_shardN`),
  на первой реплике каждого шарда — Kafka-таблица и материализованное представление
  в локальную Replicated-таблицу; вторая реплика получает данные репликацией.
- **Продюсер** — Python (`streamer/`), переиспользует генератор `gen/`, шлёт батчами
  в топик своего шарда по правилу `(realty_id - 1) % 3 + 1`.
- **Мониторинг** — Prometheus собирает метрики узлов (`:9363`) и kafka-exporter
  (`:9308`), Grafana провижинится из `configs/grafana/`.
- **Оркестрация** — Apache Airflow 3.1 (образ `docker/airflow`), база метаданных
  PostgreSQL, DAG `energosbyt_billing` в `dags/`: месячная витрина собираемости
  `mart_billing` с пересборкой партиции, ветвлением и карантином `bad_payments`.
  Подключение к ClickHouse — через connection `energosbyt_ch` из
  `configs/airflow/connections.json`, реквизитов в коде DAG нет.

```text
cmd/server/          точка входа HTTP-сервиса
internal/config/     чтение и валидация окружения
internal/httpx/      ответы, ошибки {"message"}, middleware
internal/model/      структуры предметной области
internal/handler/    ping, readings (list), payments (list)
internal/repo/       запросы к ClickHouse через *_dist
gen/                 генератор датасетов и его тесты (unittest)
streamer/            продюсер показаний и платежей в Kafka
configs/             конфиги ClickHouse, Keeper, Prometheus, Grafana
schema/001_tables.sql  Replicated DDL ON CLUSTER + *_dist
schema/002_kafka.sql   шаблон Kafka-таблиц и MV на шард
docker/airflow/      образ Airflow (Dockerfile + entrypoint)
dags/                DAG energosbyt_billing (TaskFlow API)
scripts/             schema.py, kafka_schema.py, load.py, teardown.py, streamer.sh
api/                 Postman-коллекция
```

## HTTP API

Тело ответов — JSON, поля в `snake_case`, даты `YYYY-MM-DD`, даты со временем
`YYYY-MM-DD HH:MM:SS`, ошибки — `{"message": "..."}`. Коллекция Postman — в
[api/energosbyt.postman_collection.json](api/energosbyt.postman_collection.json).
Вставок через API нет: показания и платежи приходят потоком из Kafka.

| Метод и путь | Назначение | Успех | Ошибки |
| --- | --- | --- | --- |
| `GET /ping` | Проверка доступности | `200`, пустое тело | — |
| `GET /realty/{id}/readings?date_from&date_to` | Показания за период, одно актуальное значение за дату (через `fact_meter_readings_dist FINAL`) | `200` | `400`, `404` |
| `GET /realty/{id}/payments?limit&offset` | Платежи объекта (через `fact_payments_dist`), `limit` = 10 и `offset` = 0 по умолчанию, сортировка по `created_at` по убыванию, `count` — всего платежей объекта | `200` | `400`, `404` |

## Схема данных

База `energosbyt`. Локальные таблицы создаются через `ON CLUSTER energosbyt`
с путём `/clickhouse/tables/{shard}/<имя_таблицы>` и репликой `{replica}`,
поверх — Distributed-обёртки `<имя_таблицы>_dist`. DDL — в
[schema/001_tables.sql](schema/001_tables.sql).

| Таблица | Движок | Ключ сортировки | Партиции |
| --- | --- | --- | --- |
| `dim_realty` | `ReplicatedMergeTree` | `id` | нет |
| `dim_gauges` | `ReplicatedMergeTree` | `id` | нет |
| `dim_tariffs` | `ReplicatedReplacingMergeTree(updated_at)` | `(id, valid_from)` | нет |
| `dim_users` | `ReplicatedReplacingMergeTree(updated_at)` | `id` | нет |
| `fact_gauge_bindings` | `ReplicatedVersionedCollapsingMergeTree(sign, version)` | `(realty_id, gauge_id)` | нет |
| `fact_meter_readings` | `ReplicatedReplacingMergeTree(created_at)` | `(realty_id, reading_date)` | `toYYYYMM(reading_date)` |
| `fact_invoice` | `ReplicatedMergeTree` | `(realty_id, created_at)` | `toYYYYMM(created_at)` |
| `fact_payments` | `ReplicatedMergeTree` | `(realty_id, created_at)` | `toYYYYMM(created_at)` |
| `mart_billing` | `ReplicatedMergeTree` | `(billing_month, realty_id)` | `toYYYYMM(billing_month)` |
| `bad_payments` | `ReplicatedMergeTree` | `(realty_id, created_at)` | нет |

Обоснования ключей сортировки — те же, что в лабораторной 1: показания и счета
читаются по объекту и датам, счета и платежи — с пагинацией по `created_at`,
партиции по месяцам режут периоды выборок и собираемость по месяцам.
У витрины `mart_billing` ключ `(billing_month, realty_id)`: месяц пересобирается
партицией целиком (`DROP PARTITION`), внутри месяца строка на объект,
чтение — по месяцу. У `bad_payments` ключ по объекту и дате платежа:
дежурный разбирает сироты по объектам.

Ключи шардирования Distributed-обёрток:

- все fact-таблицы — `(realty_id - 1) % 3`: объект целиком живёт на одном шарде,
  поэтому корректировки и аннулирования схлопываются, а продюсер и обёртки
  используют одно правило размещения;
- `dim_realty_dist`, `dim_gauges_dist`, `dim_users_dist` — `(id - 1) % 3`:
  справочники маленькие, равномерная разметка по тому же правилу, что у объектов;
- `dim_tariffs_dist` — `id`: две строки версий одного тарифа, шардирование
  нагрузки не требуется.

## Сценарии лабораторной 2

Все сценарии проверялись вручную на поднятом стеке.

**Показание легло на свой шард.** Отправка контрольного сообщения
(`realty_id = 1`, топик `gauges_shard1`):

```bash
echo '{"realty_id": 1, "user_id": 1, "tariff_id": 1, "gauge_id": 1, "reading_date": "2026-10-01", "day_kw": 1250, "night_kw": 300, "created_at": "2026-10-01 20:00:00"}' \
  | docker compose exec -T energosbyt_kafka kafka-console-producer --bootstrap-server localhost:9092 --topic gauges_shard1
```

Строка появилась на `ch1` и `ch2`, на остальных узлах её нет:

```sql
SELECT hostName(), count() FROM clusterAllReplicas('energosbyt', energosbyt.fact_meter_readings)
WHERE realty_id = 1 GROUP BY hostName();  -- только ch1 и ch2
```

**Репликация внутри шарда.** `clusterAllReplicas` по `fact_payments`:
счётчики ch1 == ch2, ch3 == ch4, ch5 == ch6 (плюс-минус строки на лету).

**Корректировка из потока.** Повторная отправка показания за ту же дату с более
поздним `created_at`: без `FINAL` строки две, с `FINAL` — одна, с новыми значениями.

**Сервис лабы 1 работает на кластере.** `GET /realty/1/readings?date_from=2026-10-01&date_to=2026-10-31`
вернул `count = 31` — по одной строке на день, корректировки из потока учтены.

**Отказ второй реплики.** `docker compose stop energosbyt_ch2`: контрольное
показание записалось на `ch1`. `docker compose start energosbyt_ch2`: после
старта `ch2` догнала эту строку репликацией.

**Платежи и собираемость.** После полного прогона продюсера:

```sql
SELECT
    (SELECT sum(price) FROM energosbyt.fact_payments_dist) AS paid,
    (SELECT sum(price) FROM energosbyt.fact_invoice_dist) AS charged
-- paid < charged, paid > 0: часть счетов не оплачена, часть оплачена частично
```

**Потребление читается со всех шардов.** `cluster('energosbyt', ...)` по
`fact_meter_readings` даёт три счётчика одного порядка (~по трети объектов),
панель потребления в Grafana показывает все 36 месяцев периода.

## Оркестрация (лаба 3)

DAG `energosbyt_billing` (`dags/energosbyt_billing.py`): расписание `0 3 11 * *`,
`start_date = 2023-11-01` (Москва), `catchup = False`, `max_active_runs = 1`,
ретраи 2 с паузой 15 с. Цепочка:
`refresh_billing_month → validate_billing → pick_path → quarantine/publish → summary`.
Окно прогона — месяц `data_interval_start` из контекста задачи:
триггер с датой 2023-12-15 собирает витрину ноября 2023 (`billing_month = 2023-11-01`,
партиция `202311`). Пересборка идёт через `DROP PARTITION` месяца, поэтому повторы
идемпотентны, а соседние месяцы не затрагиваются.

Сценарии проверялись на живом стеке (триггеры через REST API, как в автогрейдере):

- **Первый прогон месяца**: trigger ноября — зелёный прогон, ветка `publish`,
  строк в витрине столько же, сколько счетов за ноябрь (по одной на счёт),
  `charged`/`paid` сходятся с фактом, `debt = charged - paid`.
- **Бэкфилл**: trigger декабря и января — три месяца, три партиции,
  месяцы не смешиваются, строки каждого месяца равны его счетам.
- **Идемпотентность**: Clear прогона ноября — числа витрины не изменились,
  дублей нет.
- **Сирота в карантине**: `make demo-orphan`, Clear ноября — ветка `quarantine`,
  платёж появился в `bad_payments`, витрина не изменилась, прогон зелёный.
  `make demo-fix` убирает сироту из факта.
- **Баг пайплайна**: при намеренной поломке `refresh_billing_month`
  `validate_billing` падает после ретраев с несовпадением счётчиков в логе.

## Идемпотентность загрузки

`make setup` рассчитан на чистый кластер: повторный цикл — `make teardown`,
затем `make setup` (teardown удаляет таблицы `ON CLUSTER`, пути таблиц в Keeper,
топики и consumer groups Kafka). Повторный `make load` без очистки ведёт себя
как в лабораторной 1: версионные таблицы схлопывают повторы, а `dim_realty`,
`dim_gauges`, `fact_invoice` и `fact_gauge_bindings` дублируются физически.

## Датасеты

Генератор: `make gen`, детерминированный по `DATASET_SEED`, пишет CSV в `data/`
(`data/` и `volume/` в `.gitignore`). Показания и платежи датасетом не
загружаются — их приносит продюсер из Kafka; он переиспользует точки генератора,
поэтому поток совпадает со счетами по потреблению.

| Таблица | Строк | Состав |
| --- | --- | --- |
| `dim_realty` | 1 000 | Квартиры и нежилые помещения, 10 домов |
| `dim_gauges` | 1 099 | Счётчик на каждый объект, 99 объектов с заменой |
| `dim_tariffs` | 2 | Две версии тарифа: `2023-11-01 → 2026-11-01` и `2026-11-01 → 2099-01-01` |
| `dim_users` | 1 000 | Собственник на каждый объект |
| `fact_gauge_bindings` | 1 198 | Установка на каждый объект, 99 аннулирований и повторных установок |
| `fact_invoice` | 36 000 | Счёт за каждый месяц периода, `deadline` — 10-е число следующего месяца |
| `fact_meter_readings` | из Kafka | Показание на каждый объект за каждый день `2023-11-01 … 2026-10-31`, ~3% корректировок |
| `fact_payments` | из Kafka | ~75% счетов оплачены целиком, ~15% — двумя платежами, ~10% не оплачены |

Сценарии SCD из лабораторной 1 — в [docs/scd-scenarios.md](docs/scd-scenarios.md).

## Проверка решения

1. `git push` ветки и Pull Request в свой репозиторий (`feature/lab-2` → `main`).
2. GitHub Actions запускает проверку лабы автоматически (`.labrc` указывает номер работы).
3. Ревьюер назначается автоматически; после исправления замечаний пуш в ту же ветку перезапускает пайплайн.

## Настройка репозитория

Однократная настройка после создания репозитория из шаблона описана в
[CONTRIBUTING.md](CONTRIBUTING.md): защита ветки `main`, статус-чек «autograder»
и добавление коллабораторов из [CODEOWNERS](CODEOWNERS).
