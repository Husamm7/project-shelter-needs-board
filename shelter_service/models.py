
from sqlalchemy import Column, DateTime,Integer,String,ForeignKey,Numeric, func
from database import Base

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
