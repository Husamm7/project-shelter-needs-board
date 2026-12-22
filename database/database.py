#انشاء الاتصال مع قاعدة البيانات و ادارة جلسات الاتصال
#DB:PostgreSQL  

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base
DATABASE_URL = os.getenv("DATABASE_URL","postgresql://postgres:123456@db:5432/shelter_needs_db")

engine= create_engine(DATABASE_URL)#انشاء الاتصال ب قاعدة بيانات
SessionLocal=sessionmaker(autocommit=False,autoflush=False,bind=engine)#انشاء جلسة لمستخدم كل مرة مستخدم بيبعت طلب يتم انشاء جلسة جديدو خاصة فيه
Base=declarative_base()


def get_db():
    db=SessionLocal()
    try:
        yield db #توفر اليه عمل صحيح . في جزئية جلسات
    finally:
        db.close()

 