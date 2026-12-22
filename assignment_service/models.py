
from sqlalchemy import Column, DateTime,Integer,String,ForeignKey,Numeric, func
from database import Base

class Assignment(Base):
    __tablename__="assignments"
    assignment_id=Column(Integer,primary_key=True)
    need_id=Column(Integer, ForeignKey("needs.need_id"),nullable=False)
    organization_id=Column(Integer,ForeignKey("organizations.organization_id"),nullable=False)
    status=Column(String(20),default="ASSIGNED",server_default="ASSIGNED",nullable=False)
    assigned=Column(DateTime,server_default=func.now())
    updated_at=Column(DateTime,server_default=func.now())

class Delivery(Base):
    __tablename__="deliveries"
    delivery_id=Column(Integer,primary_key=True)
    assignment_id=Column(Integer,ForeignKey("assignments.assignment_id"),nullable=False)
    quantity=Column(Numeric(12,2),nullable=False)
    delivery_date=Column(DateTime,server_default=func.now())