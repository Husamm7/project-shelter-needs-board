# Shelter Service

خدمة **Shelter Service** هي خدمة مصغرة (Microservice) مبنية باستخدام **FastAPI** و**PostgreSQL** لإدارة الملاجئ (Shelters) واحتياجاتها (Needs)، مع دعم كامل لـ **JWT Authentication**، و**API Idempotency**، و**Consumer Idempotency** عبر نمط **Inbox Pattern** مع **RabbitMQ**.

---

## المعمارية والتقنيات (Architecture & Tech Stack)

- **Framework:** FastAPI (Python 3.12)
- **Database:** PostgreSQL مع SQLAlchemy ORM
- **Message Broker:** RabbitMQ (`pika`) عبر طابور `shelter_events`
- **Authentication:** JWT (`HS256`) باستخدام `HTTPBearer`
- **Resilience Patterns:**
  - **API Idempotency:** جدول `idempotency_keys` لمنع تكرار إنشاء الاحتياجات (`POST /shelters/{shelter_id}/needs`).
  - **Inbox Pattern:** جدول `inbox_messages` لمنع إعادة معالجة نفس الرسالة القادمة من RabbitMQ.
  - **Auto-Reconnect Consumer:** حلقة إعادة اتصال تلقائية كل 5 ثوانٍ عند انقطاع RabbitMQ.

---

## هيكل الملفات الرئيسية (Project Structure)

```text
shelter_service/
├── auth.py               # التحقق من JWT والأدوار وملكية الملجأ
├── main.py               # نقاط نهاية FastAPI ومنطق Idempotency
├── models.py             # نماذج SQLAlchemy (Shelter, Need, IdempotencyKey, InboxMessage)
└── rabbitmq_consumer.py  # مستهلك RabbitMQ مع نمط Inbox Pattern
```

---

## متغيرات البيئة (Environment Variables)

| المتغير | القيمة الافتراضية | الوصف |
| :--- | :--- | :--- |
| `JWT_SECRET` | `super-secret-key-up-distributed-systems-2026` | المفتاح السري لتوقيع/فك تشفير توكن JWT |
| `RABBITMQ_HOST` | `localhost` | عنوان خادم RabbitMQ |
| `RABBITMQ_PORT` | `5672` | منفذ RabbitMQ |
| `RABBITMQ_USER` | `shelter_board` | اسم مستخدم RabbitMQ |
| `RABBITMQ_PASSWORD` | `shelter123` | كلمة مرور RabbitMQ |
| `RABBITMQ_QUEUE` | `shelter_events` | اسم الطابور المستمع إليه |

---

## الصلاحيات والأدوار (Roles & Auth)

يتم تطبيع الأدوار تلقائياً في `auth.py`:
- `ADMIN` → وصول كامل لجميع الملاجئ.
- `SHELTER` / `SHELTER_MANAGER` → يمكنه إنشاء ملجأ واحد فقط والوصول إلى ملجئه الخاص فقط (`check_shelter_ownership`).
- `ORGANIZATION` / `ORG_MANAGER` → مدعوم في تعريف الأدوار.

---

## نقاط النهاية (API Endpoints)

| الطريقة | المسار | الصلاحية | الوصف |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | عام | فحص حالة الخدمة |
| `POST` | `/shelters` | `ADMIN`, `SHELTER` | إنشاء ملجأ جديد (مع قفل `with_for_update` لـ `SHELTER_MANAGER`) |
| `GET` | `/shelters/{shelter_id}` | مالك الملجأ / `ADMIN` | جلب تفاصيل ملجأ عبر المعرف |
| `GET` | `/shelters/name/{name}` | عام | جلب تفاصيل ملجأ عبر الاسم |
| `POST` | `/shelters/{shelter_id}/needs` | مالك الملجأ / `ADMIN` | إنشاء احتياج جديد (**يتطلب هيدر `Idempotency-Key`**) |
| `GET` | `/shelters/{shelter_id}/needs` | عام | جلب جميع احتياجات ملجأ معين |
| `GET` | `/shelters/{shelter_id}/needs/{need_id}` | عام | جلب احتياج محدد |
| `PUT` | `/shelters/{shelter_id}/needs/{need_id}` | مالك الملجأ / `ADMIN` | تحديث بيانات الاحتياج (بدون `status`) |

### مثال على إنشاء احتياج مع `Idempotency-Key`
```bash
curl -X POST "http://localhost:8002/shelters/2/needs" \
  -H "Authorization: Bearer <YOUR_JWT_TOKEN>" \
  -H "Idempotency-Key: req-need-001" \
  -H "Content-Type: application/json" \
  -d '{
    "shelter_id": 2,
    "description": "Needed food supplies",
    "category": "Food",
    "quantity": 10.5,
    "unit": "kg"
  }'
```
- إذا تكرر نفس `Idempotency-Key` بنفس البيانات (`request_hash`) → يُرجع نفس الاستجابة المخزنة دون إنشاء سجل جديد.
- إذا تكرر نفس `Idempotency-Key` ببيانات مختلفة → يُرجع `409 Conflict`.

---

## مستهلك RabbitMQ ونمط Inbox (`rabbitmq_consumer.py`)

يستمع المستهلك للطابور `shelter_events` ويعالج الأحداث التالية:
- `NeedAssigned` → تحديث حالة الاحتياج إلى `ASSIGNED`.
- `AssignmentCancelled` → إعادة حالة الاحتياج إلى `OPEN`.
- `NeedFulfilled` → تحديث حالة الاحتياج إلى `FULFILLED`.

### آلية منع التكرار (Idempotency)
1. استخراج `message_id` من محتوى الرسالة أو `properties.message_id`، وفي حال عدم توفره يتم حساب `SHA-256` لمحتوى الرسالة (`body`).
2. محاولة إدخال `message_id` في جدول `inbox_messages` باستخدام `INSERT ... ON CONFLICT DO NOTHING`.
3. إذا كانت الرسالة موجودة مسبقاً يتم تجاهلها وعمل `basic_ack` فوراً.
4. يتم حفظ سجل `inbox_messages` وتحديث جدول `needs` ضمن نفس الـ **Database Transaction**.

---

## التشغيل (Running the Service)

### 1. عبر Docker
```bash
docker build -t shelter-service .
docker run -p 8002:8002 shelter-service
```

### 2. تشغيل المستهلك (Consumer)
```bash
python -m shelter_service.rabbitmq_consumer
```

---

## توثيق اختبارات الاعتمادية (Reliability & Resilience Tests)

تم التحقق من الاختبارات التالية بنجاح على الكيانات (`need_id = 7`, `assignment_id = 4`, `delivery_id = 3`):

| الاختبار | النطاق | النتيجة |
| :--- | :--- | :--- |
| **API Idempotency** | `POST /shelters/{shelter_id}/needs` مع `Idempotency-Key` | PASSED |
| **Consumer Idempotency** | إعادة نشر `NeedAssigned` (`event_id = 6`) إلى `shelter_events` — بقاء `need_id = 7` بحالة `ASSIGNED` دون أخطاء | PASSED |
| **Service Failure Recovery** | إيقاف RabbitMQ أثناء `NeedFulfilled` (`event_id = 7`)، بقاء الحدث في `assignment_outbox` ثم إعادة النشر التلقائي بعد التشغيل ووصول `need_id = 7` إلى `FULFILLED` | PASSED |