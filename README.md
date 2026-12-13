# 1C FBS Stock Gateway Contract (Wildberries API v3 & Ozon Seller API)

Открытый REST-контракт, серверный BSL-модуль для **1С:Предприятие 8.3** (УТ 11, УНФ, КА 2, ERP) и минимальный локальный mock-приёмник на FastAPI для асинхронного выноса синхронизации остатков FBS/DBS/rFBS из 1С во внешний шлюз.

## Зачем этот паттерн

Вместо того чтобы фоновые регламентные задания 1С зависали на таймаутах маркетплейсов, лимитах `429`, техработах `406`, потоварных кулдаунах Ozon (`35–120` сек) и частых ломках контрактов (как переход Wildberries API v3 на `chrtId`), 1С делает **один короткий `POST`-запрос** с заголовком `X-Idempotency-Key` и за `~200 мс` получает `202 Accepted`.

Вся сетевая очередь, расчёт дельт, агрегация складов `N -> 1`, страховой запас и **карантин случайных массовых нулей (Safety Circuit Breaker)** работают во внешнем сервисе без снятия типовой 1С с поддержки.

## Состав репозитория

* `bsl/ОбменОстаткамиШлюзV3.bsl` — чистый общий серверный модуль для 1С 8.3 (кроссплатформенный `ЗащищенноеСоединениеOpenSSL`, без `&НаСервере` и `Сообщить`).
* `openapi.yaml` — спецификация OpenAPI 3.1 для эндпоинтов `POST /api/v1/ingest/stocks` и `GET /api/v1/ingest/batches/{batch_id}`.
* `mock_receiver.py` — локальный приёмник на FastAPI с проверкой Bearer-токена, поддержкой `X-Idempotency-Key` и просмотром статуса пакета.

## Быстрый локальный тест за 2 минуты

```bash
pip install -r requirements.txt
uvicorn mock_receiver:app --host 127.0.0.1 --port 8088
```

Добавьте код из `bsl/ОбменОстаткамиШлюзV3.bsl` в общий серверный модуль 1С 8.3 (флаг **Сервер**) и вызовите `ТестОтправкиНаЛокальныйМок()` — 1С получит `HTTP 202 Accepted` с телом `{"batch_id": "...", "status": "accepted", "duplicate": false}`.

Проверка через `curl`:

```bash
curl -X POST http://127.0.0.1:8088/api/v1/ingest/stocks \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer local-dev-token" \
  -H "X-Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000" \
  -d '{
    "mode": "delta",
    "source_updated_at": "2026-12-12T10:00:00Z",
    "warehouse_1c_code": "MAIN",
    "items": [
      {"sku_1c": "TEST-SKU-001", "qty": 12},
      {"sku_1c": "TEST-SKU-002", "qty": 0}
    ]
  }'
```

## Живой пример реализации (режим `DRY_RUN`)

Посмотреть эталонную реализацию шлюза (`wb-api-stock-sync v3`: карантин массовых нулей с `ACTIVE_QUARANTINE_LOCK`, поддержка `chrtId` WB v3, потоварные кулдауны Ozon и фоновая сверка дрейфа `reconcile`) можно на открытом стенде в безопасном режиме `DRY_RUN_MODE=true` (внешние запросы в WB/Ozon отключены):

* **Демо-стенд:** https://demo-stocks.blessgate.ru
* **Связь с автором (технические вопросы и внедрение в переписке):** Telegram `@bleS5K`

## Лицензия

MIT — свободно используйте BSL-модуль, OpenAPI-контракт и mock-приёмник в своих проектах 1С и на любом backend-стеке (Python, Go, .NET, Node.js).
