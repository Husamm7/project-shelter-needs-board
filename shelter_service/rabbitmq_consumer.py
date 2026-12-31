import pika
import json
import os
import logging
import hashlib
import time

from sqlalchemy.dialects.postgresql import insert
from database.database import SessionLocal
from shelter_service.models import Need, InboxMessage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def handle_message(ch, method, properties, body):

    db = SessionLocal()

    try:
        # 1. تحويل الرسالة إلى Dictionary
        message = json.loads(body)

        if not isinstance(message, dict):
            raise ValueError("Message must be a JSON object")

        # 2. استخراج Message ID
        #عمل واحد فريد لانه في حالة عدم وجود message_id في الرسالة، سيتم إنشاء معرف فريد باستخدام hashlib.sha256 على محتوى الرسالة (body). هذا يضمن أن كل رسالة لها معرف فريد حتى لو لم يتم توفيره صراحة في الرسالة.
        #خل موقت لانه publisher كود يلي فيه لا يرسل معرف ؤسالة

        message_id = (
    message.get("message_id")
    or getattr(properties, "message_id", None)
    or hashlib.sha256(body).hexdigest()
)


        # 3. استخراج Payload
        payload = message.get("payload", message)

        if not isinstance(payload, dict):
            raise ValueError("Payload must be a JSON object")

        # 4. استخراج نوع الحدث
        event = (
            message.get("event")
            or message.get("event_type")
            or message.get("type")
            or payload.get("event")
            or payload.get("event_type")
            or payload.get("type")
        )

        need_id = (
            payload.get("need_id")
            or message.get("need_id")
        )

        # 5. التحقق من البيانات
        if event not in (
            "NeedAssigned",
            "AssignmentCancelled",
            "NeedFulfilled"
        ):
            logger.error("Unknown event: %s", event)
            ch.basic_nack(
                delivery_tag=method.delivery_tag,
                requeue=False
            )
            return

        if need_id is None:
            logger.error("Need ID is missing")
            ch.basic_nack(
                delivery_tag=method.delivery_tag,
                requeue=False
            )
            return

        # 6. محاولة إدخال الرسالة في Inbox
        stmt = (
            insert(InboxMessage)
            .values(
                message_id=str(message_id),
                event_type=event
            )
            .on_conflict_do_nothing(
                index_elements=["message_id"]
            )
            .returning(InboxMessage.message_id)
        )

        inserted_id = db.execute(stmt).scalar_one_or_none()

        # 7. إذا كانت الرسالة معالجة سابقًا
        if inserted_id is None:

            db.rollback()

            logger.info(
                "Duplicate message ignored: %s",
                message_id
            )

            ch.basic_ack(
                delivery_tag=method.delivery_tag
            )
            return

        # 8. البحث عن Need
        need = db.query(Need).filter(
            Need.need_id == need_id
        ).first()

        if need is None:

            db.rollback()

            logger.error("Need not found: %s", need_id)

            ch.basic_nack(
                delivery_tag=method.delivery_tag,
                requeue=False
            )
            return

        # 9. تحديث حالة Need
        if event == "NeedAssigned":
            need.status = "ASSIGNED"

        elif event == "AssignmentCancelled":
            need.status = "OPEN"

        elif event == "NeedFulfilled":
            need.status = "FULFILLED"

        # 10. حفظ Inbox وتحديث Need معًا
        db.commit()

        logger.info(
            "Processed message %s, need %s -> %s",
            message_id,
            need_id,
            need.status
        )

        # 11. تأكيد المعالجة
        ch.basic_ack(
            delivery_tag=method.delivery_tag
        )

    except (ValueError, json.JSONDecodeError) as exc:

        db.rollback()
        logger.error("Invalid message: %s", exc)

        ch.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=False
        )

    except Exception:

        db.rollback()
        logger.exception("Error processing RabbitMQ message")

        ch.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=True
        )

    finally:
        db.close()


def start_consumer():

    credentials = pika.PlainCredentials(
        os.getenv("RABBITMQ_USER", "shelter_board"),
        os.getenv("RABBITMQ_PASSWORD", "shelter123")
    )

    parameters = pika.ConnectionParameters(
        host=os.getenv("RABBITMQ_HOST", "localhost"),
        port=int(os.getenv("RABBITMQ_PORT", "5672")),
        credentials=credentials,
        heartbeat=30,
        blocked_connection_timeout=10
    )

    connection = pika.BlockingConnection(parameters)

    try:
        channel = connection.channel()

        queue_name = os.getenv(
            "RABBITMQ_QUEUE",
            "shelter_events"
        )

        channel.queue_declare(
            queue=queue_name,
            durable=True
        )

        channel.basic_qos(prefetch_count=1)

        channel.basic_consume(
            queue=queue_name,
            on_message_callback=handle_message,
            auto_ack=False
        )

        logger.info(
            "Shelter Consumer listening on %s",
            queue_name
        )

        channel.start_consuming()

    finally:
        if connection.is_open:
            connection.close()



if __name__ == "__main__":

    while True:#ل  آلية لإعادة محاولة الاتصال عند حدوث أخطاء الاتصال المحددة.
        try:
            start_consumer()

        except (
            pika.exceptions.AMQPConnectionError,
            pika.exceptions.StreamLostError,
            OSError
        ) as e:

            logger.error(
                "RabbitMQ connection lost: %s", e
            )

            logger.info(
                "Retrying connection in 5 seconds..."
            )

            time.sleep(5)
