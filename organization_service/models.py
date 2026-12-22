
from sqlalchemy import Column, DateTime,Integer,String,ForeignKey, func
from sqlalchemy.orm import declarative_base
from database import Base

class Organization(Base):
    __tablename__="organizations"
    organization_id=Column(Integer,primary_key=True)
    name=Column(String(150),nullable=False)
    contact_email=Column(String(255),nullable=False)
    phone=Column(String(150))
    created_at=Column(DateTime,server_default=func.now())

