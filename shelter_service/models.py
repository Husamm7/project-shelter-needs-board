
from sqlalchemy import Column, DateTime,Integer,String,ForeignKey,Numeric, func
from database.database import Base

from sqlalchemy import Column, BigInteger, String, Integer, DateTime, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB

class Shelter(Base):
    __tablename__="shelters"
    shelter_id=Column(Integer,primary_key=True)
    name=Column(String(200),nullable=False)
    location=Column(String(250),nullable=False)
    capacity=Column(Integer,nullable=False)
    created_at=Column(DateTime,server_default=func.now())

class Need(Base):
    __tablename__="needs"
    need_id=Column(Integer,primary_key=True)
    shelter_id=Column(Integer,ForeignKey("shelters.shelter_id"),nullable=False)
    description=Column(String(200),nullable=False)
    category=Column(String(100),nullable=False)
    quantity=Column(Numeric(12,2),nullable=False)
    unit=Column(String(50),nullable=False)
    status=Column(String(20),default="OPEN",server_default="OPEN",nullable=False)
    created_at=Column(DateTime,server_default=func.now())




class IdempotencyKey(Base):#تمثل هذه الفئة جدولًا في قاعدة البيانات لتخزين مفاتيح عدم التكرار (idempotency keys) التي تساعد في منع تنفيذ نفس الطلب عدة مرات. تحتوي الفئة على أعمدة لتخزين معرف المفتاح، ومعرف المستخدم، ونقطة النهاية (endpoint) التي تم استدعاؤها، وهاش الطلب (request hash)، وجسم الاستجابة (response body)، ورمز الحالة (status code)، وتاريخ الإنشاء (created_at). كما يتم تعريف قيد فريد (UniqueConstraint) لضمان عدم وجود مفتاح عدم التكرار مكرر لنفس المستخدم ونفس نقطة النهاية.
    __tablename__ = "idempotency_keys"

    id = Column(BigInteger, primary_key=True)

    idempotency_key = Column(String(255), nullable=False)

    user_id = Column(BigInteger, nullable=False)

    endpoint = Column(String(255), nullable=False)

    request_hash = Column(String(64), nullable=False)

    response_body = Column(JSONB)

    status_code = Column(Integer)

    created_at = Column(DateTime, server_default=func.now())

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "endpoint",
            "idempotency_key",
            name="uq_idempotency_key"
        ),
    )


    #inbox class 
class InboxMessage(Base):
    __tablename__ = "inbox_messages"

    message_id = Column(
        String(255),
        primary_key=True
    )

    event_type = Column(
        String(100),
        nullable=False
    )

    processed_at = Column(
        DateTime,
        server_default=func.now()
    )