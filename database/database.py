#انشاء الاتصال مع قاعدة البيانات و ادارة جلسات الاتصال
#DB:PostgreSQL  

import os
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)


DATABASE_URL = os.getenv("DATABASE_URL","postgresql://postgres:123456@db:5432/shelter_needs_db")

engine= create_engine(DATABASE_URL, pool_pre_ping=True, connect_args={"connect_timeout": 3}) #انشاء الاتصال ب قاعدة بيانات
SessionLocal=sessionmaker(autocommit=False,autoflush=False,bind=engine)#انشاء جلسة لمستخدم كل مرة مستخدم بيبعت طلب يتم انشاء جلسة جديدو خاصة فيه
Base=declarative_base()

#سوف يتم تنفيذ استعلام بسيط للتحقق من الاتصال بقاعدة البيانات
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(min=1, max=5),
    retry=retry_if_exception_type(OperationalError),
    reraise=True)

def check_connection():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))#يتم تنفيذ استعلام بسيط للتحقق من الاتصال بقاعدة البيانات


def get_db():
    db=SessionLocal()
    try:
        yield db #توفر اليه عمل صحيح . في جزئية جلسات
    finally:
        db.close()

 