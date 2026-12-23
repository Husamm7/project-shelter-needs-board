import pika
import json

from database.database import SessionLocal
from shelter_service.models import Need

def handle_message(ch , method, properties, body):#ch :قناة الاتصال مع RabbitMQ، method : معلومات حول الرسالة المستلمة، properties : خصائص الرسالة، body : محتوى الرسالة

    db = SessionLocal()
    try:
        message = json.loads(body)#لتحويل الرسالة من JSON إلى قاموس Python لتسهيل الوصول إلى البيانات
        event = message.get("event")#للحصول على نوع الحدث من الرسالة
        need_id = message.get("need_id")#للحصول على معرف الحاجة من الرسالة
        #status = message.get("status")#للحصول على الحالة من الرسالة
        need = db.query(Need).filter(Need.need_id == need_id).first()
        
        if need is None:
            print(f"Need with id {need_id} not found")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)  # رفض الرسالة وعدم إعادة وضعها في قائمة الانتظار لعدم وجود الحاجة
            return
        if event =="NeedAssigned":#event : نوع الحدث المستلم من الرسالة، في هذه الحالة يتم التحقق مما إذا كان الحدث هو "NeedAssigned" (تم تعيين الحاجة)
            need.status = "Assigned"
        elif event=="AssigmnentCanceled":#event : نوع الحدث المستلم من الرسالة، في هذه الحالة يتم التحقق مما إذا كان الحدث هو "AssigmnentCanceled" (تم إلغاء تعيين الحاجة)
            need.status = "OPEN"
        elif event=="NeedFulfilled":#event : نوع الحدث المستلم من الرسالة، في هذه الحالة يتم التحقق مما إذا كان الحدث هو "NeedFulfilled" (تم تلبية الحاجة)
            need.status = "Fulfilled"
        else:
            print(f"Unknown event type: {event}")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)  # رفض الرسالة وعدم إعادة وضعها في قائمة الانتظار لعدم معرفة نوع الحدث
            return
        db.commit()  # حفظ التغييرات في قاعدة البيانات
        ch.basic_ack(delivery_tag=method.delivery_tag)  # تأكيد استلام الرسالة ومعالجتها بنجاح، مما يؤدي إلى إزالة الرسالة من قائمة الانتظار    
    except Exception as e:
        db.rollback()
        print(f"Error updating need: {e}")
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)  # إعادة الرسالة إلى قائمة الانتظار لإعادة المحاولة
    finally:
        db.close()

def start_consumer():
    connection = pika.BlockingConnection(pika.ConnectionParameters(host='shelter_board',credentials = pika.PlainCredentials(
    "shelter_board",
    "shelter123"
)))  # إنشاء اتصال مع RabbitMQ
    channel = connection.channel()  # إنشاء قناة اتصال

    channel.queue_declare(queue='shelter_events', durable=True)  # إعلان عن قائمة الانتظار التي سيتم الاستماع إليها
    channel.basic_qos(prefetch_count=1)  # تحديد عدد الرسائل التي يمكن استلامها قبل تأكيد المعالجة (لتجنب التحميل الزائد)
    
    channel.basic_consume(queue='shelter_events', on_message_callback=handle_message)  # تسجيل دالة الاستدعاء لمعالجة الرسائل المستلمة
    
    print('Waiting for messages. To exit press CTRL+C')
    channel.start_consuming()  # بدء الاستماع للرسائل
    