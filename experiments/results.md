# RabbitMQ outage experiment (Assignment Service only)

Setup: one machine, PostgreSQL 16 and RabbitMQ without Docker, one uvicorn process,
synthetic data, 100 sequential requests per row, broker stopped with `rabbitmqctl stop_app`.
Shelter consumer not running. schema.sql was fixed locally for this run.

| phase | request | n | p50 ms | p95 ms |
|---|---|---|---|---|
| normal | create | 100 | 6.4 | 15.3 |
| normal | approve | 100 | 5.8 | 13.2 |
| broker down | create | 100 | 6.2 | 6.8 |
| broker down | approve | 100 | 5.6 | 6.1 |
| recovered | create | 100 | 6.4 | 8.8 |
| recovered | approve | 100 | 5.8 | 7.9 |

Events waiting in the outbox during the outage: 100. All published 2 s after restart. Pending afterwards: 0.




# Publisher–Consumer Integration Test

## Objective

Verify integration between **Assignment Service (Publisher)**, **RabbitMQ**, **Shelter Consumer**, and **PostgreSQL** for the `NeedAssigned` event.

## Test Flow

1. Create a test Need through Shelter Service; its initial status is `OPEN`.
2. Create an Assignment through Assignment Service; its initial status is `PENDING`.
3. Approve the Assignment to enqueue a `NeedAssigned` event in the Outbox.
4. The Outbox Worker publishes the event to RabbitMQ.
5. Shelter Consumer processes the event and changes the Need status to `ASSIGNED`.
6. The test polls Shelter Service to verify the updated status.

## Prerequisites

- Docker Compose services running, including PostgreSQL, RabbitMQ, Assignment Service, Shelter Service, and Shelter Consumer.
- Valid ADMIN JWT token.
- Existing test Shelter and Organization.
- Python with `pytest` and `requests` installed.

## Test Data

The following test data was used during
the Publisher-Consumer integration test.

### Shelter Information

- Shelter Name: Husam Test Shelter
- Shelter ID: 2
- Location: Gaza City
- Capacity: 100

### Organization Information

- Organization Name: Husam Test Organization
- Organization ID: 1
- Contact Email: husam.org.test@example.com
- Phone: 0590000000

### Test Need

- Need ID: 4
- Initial Status: OPEN
- Final Status: ASSIGNED

### Test Result

- Event: NeedAssigned
- Result: PASSED
- Execution Time: 1.50 seconds


## Configure (Windows CMD)

Run from the project root, in the same CMD session as pytest:

```cmd
set TEST_SHELTER_ID=2
set TEST_ORGANIZATION_ID=1
set SHELTER_URL=http://localhost:8002
set ASSIGNMENT_URL=http://localhost:8003
set "TEST_JWT_TOKEN=PASTE_VALID_ADMIN_TOKEN_HERE"
```

The IDs above are from the local test setup. Replace them if necessary. Never commit a real JWT token.

## Run

```cmd
python -m pytest experiments/integration_test.py -v -s
```

## Actual Test Result (2026-12-31)

```text
Test Need created successfully: 4
Current Need status: OPEN
Current Need status: OPEN
Current Need status: ASSIGNED
Publisher-Consumer integration test PASSED
1 passed in 1.50s
```

**Result: PASSED.** The test verified that the Need transitioned from `OPEN` to `ASSIGNED` after approval through the real Assignment Service.



## AssignmentCancelled Integration Test (2026-12-31)

- **Shelter ID:** 2 (`Husam Test Shelter`)
- **Organization ID:** 1 (`Husam Test Organization`)
- **Need ID:** 5 (`AssignmentCancelled Need`)
- **Assignment ID:** 2 (`PENDING` -> `ASSIGNED` -> `CANCELLED`)
- **Outbox Record:** `id = 3`, event `AssignmentCancelled`, payload `status = OPEN`, `attempts = 1`, `last_error = null`, `published_at = 2026-12-31 10:59:18.225027+00`
- **Final Need Status (`psql`):** `OPEN`
- **Result:** PASSED


## NeedFulfilled Integration Test (2026-12-31)

- **Shelter ID:** 2
- **Organization ID:** 1
- **Need ID:** 6 (`need_test_NeedFulfilled_01 Need`)
- **Assignment ID:** 3 (`PENDING` -> `ASSIGNED` -> `IN_PROGRESS` -> `FULFILLED`)
- **Deliveries:**
  - `delivery_id = 1`: quantity `10.00` (`total_delivered = 10`, `remaining_quantity = 0.50`, status `IN_PROGRESS`)
  - `delivery_id = 2`: quantity `0.50` (`total_delivered = 10.50`, `remaining_quantity = 0.00`, status `FULFILLED`, at `2026-12-31T11:22:31.327062`)
- **RabbitMQ (`shelter_events`):** Observed message rate peaks matching `NeedAssigned` and `NeedFulfilled` dispatch; final queue state `idle`, `Consumers = 1`, `Ready = 0`, `Unacked = 0`, `Total = 0`.
- **Final Need Status (`psql`):** `FULFILLED`
- **Result:** PASSED


## Consumer Idempotency Test (2026-12-31)

- **Queue:** `shelter_events` (RabbitMQ Management UI manual re-publish)
- **Source Event:** `event_id = 6` (`NeedAssigned`, `assignment_id = 4`, `need_id = 7`, `organization_id = 1`)
- **Action:** Re-published identical `NeedAssigned` payload to `shelter_events`
- **Database Verification (`shelter_needs_db.needs`):** `need_id = 7` remained `ASSIGNED` with no duplicate/conflicting state transition
- **Result:** PASSED


## Service Failure Recovery Test (2026-12-31)

- **Simulated Outage:** Stopped RabbitMQ (`rabbitmq`), then recorded `delivery_id = 3` (`quantity = 10.50`) on `assignment_id = 4` (`need_id = 7` -> `FULFILLED`)
- **Outbox Persistence & Retry (`assignment_outbox`):** `event_id = 7` (`NeedFulfilled`) remained un-published (`published_at IS NULL`) with `attempts = 3` and `last_error = "[Errno -2] Name or service not known"`
- **Recovery:** Restarted RabbitMQ; Outbox Worker retried and published `event_id = 7` at `2026-12-31 11:46:35.93723+00` (`attempts = 7`, `last_error` cleared)
- **Final Need Status (`shelter_needs_db.needs`):** `need_id = 7`, `shelter_id = 2`, `status = FULFILLED`
- **Result:** PASSED








### الكيانات المستخدمة في الاختبار (Test Entities)

| الكيان | المعرف (ID) | ملاحظات |
| :--- | :--- | :--- |
| **Shelter** | `shelter_id = 2` | الملجأ الذي يملك الاحتياج |
| **Need** | `need_id = 7` | انتقل من `OPEN` → `ASSIGNED` → `FULFILLED` |
| **Assignment** | `assignment_id = 4` | مرتبط بـ `organization_id = 1` و`need_id = 7` |
| **Delivery** | `delivery_id = 3` | كمية التسليم `10.50` (`remaining_quantity = 0.00`) |
ّّ|**Organization**|`organization_id=1`|
### نتائج الاختبارات (Test Scenarios & Results)

| الاختبار | النطاق | النتيجة |
| :--- | :--- | :--- |
| **API Idempotency** | `POST /shelters/{shelter_id}/needs` مع `Idempotency-Key` | PASSED |
| **Consumer Idempotency** | إعادة نشر `NeedAssigned` (`event_id = 6`) إلى `shelter_events` | PASSED |
| **Service Failure Recovery** | إيقاف RabbitMQ أثناء `NeedFulfilled` (`event_id = 7`) ثم إعادة التشغيل | PASSED |

### تفاصيل السيناريوهات الفعلية (2026-12-31)

#### 1. Consumer Idempotency Test (`NeedAssigned`)
* **Event:** `event_id = 6` (`assignment_outbox`)
* **Payload الذي أُعيد نشره يدوياً إلى `shelter_events`:**
  ```json
  {"event": "NeedAssigned", "status": "ASSIGNED", "need_id": 7, "occurred_at": "2026-12-31T11:34:47.318488+00:00", "assignment_id": 4, "organization_id": 1}
  ```
* **التحقق في `shelter_needs_db.needs`:** بقي السجل `need_id = 7` (`shelter_id = 2`) بحالة `ASSIGNED` دون أي تكرار أو تعارض أو خطأ.

#### 2. Service Failure Recovery Test (`NeedFulfilled`)
* **المحاكاة:** إيقاف خدمة RabbitMQ (`rabbitmq`) ثم تسجيل التسليم `delivery_id = 3` (`quantity = 10.50`) على `assignment_id = 4`.
* **أثناء الانقطاع (`assignment_outbox`):**
  * `event_id = 7`, `event_type = NeedFulfilled`
  * `created_at = 2026-12-31 11:44:41.861011+00`
  * `published_at = NULL`, `attempts = 3`
  * `last_error = [Errno -2] Name or service not known`
* **بعد إعادة تشغيل RabbitMQ:**
  * تم نشر الحدث تلقائياً عند `published_at = 2026-12-31 11:46:35.93723+00` (`attempts = 7`, `last_error` فارغ).
* **التحقق النهائي في `shelter_needs_db.needs`:** تحوّل `need_id = 7` (`shelter_id = 2`) إلى حالة **`FULFILLED`**.




> Run integration tests against a dedicated test database where possible because they create persistent records.
