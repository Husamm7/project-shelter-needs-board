# Assignment Service — خدمة الإسناد والتسليم

هذه الخدمة هي الجزء المسؤول عن إسناد مؤسسة إلى احتياج في مركز إيواء، ومتابعة حالة الإسناد والتسليم والإلغاء. لا تدير هذه الخدمة بيانات المراكز أو المؤسسات نفسها؛ تقرأ الحد الأدنى من بياناتهما من قاعدة البيانات المشتركة.

## الوظائف المنفذة

1. المؤسسة ترسل طلب تغطية احتياج، ويُحفظ بحالة `PENDING`.
2. مدير مركز الإيواء المرتبط بالاحتياج يستطيع الموافقة أو الرفض.
3. عند الموافقة تصبح الحالة `ASSIGNED`، مع منع وجود إسناد نشط آخر لنفس الاحتياج.
4. المؤسسة تسجل التسليمات الجزئية.
5. عند وصول مجموع التسليمات إلى كمية الاحتياج تصبح الحالة `FULFILLED`.
6. يمكن إلغاء الطلب المعلّق أو الإسناد النشط قبل تسجيل أي تسليم.
7. كل عملية إنشاء طلب تستخدم `Idempotency-Key` لمنع تكرار الأثر عند إعادة إرسال الطلب.
8. أحداث RabbitMQ تُحفظ أولاً في جدول Outbox داخل نفس معاملة قاعدة البيانات، ثم يعيد العامل نشرها حتى يؤكد RabbitMQ استلامها.

## المسارات

| Method | Path | الوظيفة |
|---|---|---|
| GET | `/health` | فحص الخدمة |
| POST | `/assignments` | طلب إسناد احتياج لمؤسسة |
| GET | `/assignments` | عرض الإسنادات المسموح للمستخدم برؤيتها |
| GET | `/assignments/{id}` | عرض إسناد محدد |
| POST | `/assignments/{id}/approve` | موافقة مدير المركز |
| POST | `/assignments/{id}/reject` | رفض مدير المركز |
| POST | `/assignments/{id}/cancel` | إلغاء طلب أو إسناد |
| POST | `/assignments/{id}/deliveries` | تسجيل تسليم كلي أو جزئي |
| GET | `/assignments/{id}/deliveries` | عرض تسليمات الإسناد |

## الصلاحيات

الخدمة تقرأ JWT الصادر من Auth Service. أسماء الأدوار في نسخة Auth الحالية مختلفة عن أسماء دليل المواصفات، لذلك تتعامل الخدمة مع الاسمين:

- `ADMIN`: صلاحيات إدارية عامة.
- `SHELTER` أو `SHELTER_MANAGER`: مدير مركز؛ يستطيع الموافقة والرفض والإلغاء داخل مركزه فقط.
- `ORGANIZATION` أو `ORG_MANAGER`: مدير مؤسسة؛ يستطيع طلب الإسناد ومتابعة إسنادات مؤسسته وتسجيل التسليمات الخاصة بها فقط.

يجب أن يكون `JWT_SECRET` مطابقاً تماماً للقيمة المستخدمة في Auth Service. القيمة الافتراضية الموجودة بالكود للتوافق مع نسخة التطوير الحالية فقط؛ لا تستخدمها في بيئة إنتاج.

## قاعدة البيانات والترحيل

قبل تشغيل الخدمة، يجب أن تكون الجداول الأساسية التالية موجودة في PostgreSQL:

- `shelters`
- `needs`
- `organizations`
- `assignments`
- `deliveries`

ثم شغّل ترحيل هذه الخدمة مرة واحدة:

```bash
python -m assignment_service.migrate
```

الترحيل يضيف حالتي `PENDING` و`REJECTED`، وقيداً فريداً جزئياً يمنع أكثر من إسناد نشط لنفس الاحتياج، وجدول Idempotency، وجدول Outbox.

**مهم:** لا تشغّل الترحيل قبل نجاح إنشاء الجداول الأساسية. راجع ملف `INTEGRATION_NOTES_AR.md` الموجود بجانب مجلد الخدمة في الحزمة؛ فيه ملاحظات على ملف `database/schema.sql` الحالي.

## التشغيل المحلي على Windows

شغّل PostgreSQL وRabbitMQ أولاً من جذر المشروع:

```powershell
docker compose up -d db rabbitmq
```

ثم من جذر المشروع:

```powershell
pip install -r assignment_service/requirements.txt
$env:DATABASE_URL="postgresql://postgres:123456@localhost:5432/shelter_needs_db"
$env:JWT_SECRET="ضع نفس قيمة JWT_SECRET الموجودة في Auth Service"
$env:RABBITMQ_HOST="localhost"
$env:RABBITMQ_USER="shelter_board"
$env:RABBITMQ_PASSWORD="shelter123"
python -m assignment_service.migrate
uvicorn assignment_service.main:app --reload --port 8003
```

افتح Swagger من:

`http://127.0.0.1:8003/docs`

لإيقاف عامل Outbox أثناء الاختبار فقط:

```powershell
$env:ASSIGNMENT_OUTBOX_WORKER_ENABLED="false"
```

## مثال طلب جديد

يجب إرسال JWT صالح في `Authorization` ومفتاح فريد في `Idempotency-Key`.

```http
POST /assignments
Authorization: Bearer <JWT>
Idempotency-Key: shelter-need-001-request-01
Content-Type: application/json
```

```json
{
  "need_id": 1
}
```

مدير المؤسسة لا يرسل `organization_id`؛ الخدمة تأخذه من JWT حتى لا يستطيع المستخدم طلب احتياج باسم مؤسسة أخرى. مدير النظام فقط يستطيع تحديد `organization_id` يدوياً.

## أحداث RabbitMQ

ترسل الخدمة إلى الطابور الدائم `shelter_events`:

- `NeedAssigned`: بعد موافقة مدير المركز.
- `AssignmentCancelled`: عند إلغاء إسناد نشط قبل تسجيل تسليم.
- `NeedFulfilled`: عند اكتمال كمية الاحتياج.

تُحفظ الأحداث في `assignment_outbox` مع تحديث قاعدة البيانات، ثم تُنشر في الخلفية مع إعادة المحاولة عند تعطل RabbitMQ.

## Docker

ملف Dockerfile موجود داخل هذه الخدمة. عند إضافة الخدمة إلى `docker-compose.yml` في جذر المشروع استخدم:

```yaml
  assignment_service:
    build:
      context: .
      dockerfile: assignment_service/Dockerfile
    container_name: assignment-service
    ports:
      - "8003:8003"
    environment:
      DATABASE_URL: postgresql://postgres:123456@db:5432/shelter_needs_db
      JWT_SECRET: ${JWT_SECRET}
      RABBITMQ_HOST: rabbitmq
      RABBITMQ_PORT: 5672
      RABBITMQ_USER: shelter_board
      RABBITMQ_PASSWORD: shelter123
      RABBITMQ_QUEUE: shelter_events
      ASSIGNMENT_OUTBOX_WORKER_ENABLED: "true"
    depends_on:
      db:
        condition: service_healthy
      rabbitmq:
        condition: service_started
    restart: unless-stopped
```
