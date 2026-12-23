from fastapi import FastAPI ,Depends ,HTTPException
from pyparsing import Literal
from pyparsing import Literal
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from database.database import get_db

from shelter_service.models import Shelter,Need


app = FastAPI(title="Shelter Service")

class ShelterCreate(BaseModel):
    name: str= Field( pattern=r"^[a-zA-Z\u0621-\u064A\s\-]+$", examples=["Gaza Shelter"])
    location: str = Field(
    min_length=2,
    max_length=250,
    pattern=r"^[a-zA-Z\u0621-\u064A\s\-]+$",#ليسمح باللغة العربية والانجليزية والفراغ والشرطة
    examples=["Gaza City"])
    capacity: int= Field(gt=0, examples=[100])



class NeedCreate(BaseModel):
    shelter_id: int
    description: str = Field(min_length=2, max_length=200, examples=["Needed food supplies"])
    category: str = Field(min_length=2, max_length=100, examples=["Food"])
    quantity: float = Field(gt=0, examples=[10.5])
    unit: str = Field(min_length=1, max_length=50, examples=["kg"])
    # لم نضف status هنا لأنه سيتم تعيينه تلقائيًا إلى "OPEN" عند إنشاء الحاجة الجديدة
class NeedUpdate(BaseModel):
    description: str |None= Field(default=None, min_length=2, max_length=200, examples=["Needed food supplies"])
    category: str|None = Field(default=None, min_length=2, max_length=100, examples=["Food"])
    quantity: float|None = Field(default=None, gt=0, examples=[10.5])
    unit: str |None = Field(default=None, min_length=1, max_length=50, examples=["kg"])
    #لم نضف status لانها مرتبطة ب Assignment و سيتم تعديلها من خلال endpoint اخر



#POST /shelters
@app.post("/shelters", status_code=201)
def create_shelter(shelter: ShelterCreate, db: Session = Depends(get_db)):

    name = shelter.name.strip()#لتجنب الفراغات الزائدة في الاسم
    # التحقق إذا كان الاسم موجوداً
    existing_shelter = db.query(Shelter).filter( Shelter.name == name).first()
    if existing_shelter:
        raise HTTPException(status_code=409, detail="Shelter with this name already exists")#يوجد تعارض مع اسم مأوى موجود بالفعل
    new_shelter = Shelter(name=name, location=shelter.location, capacity=shelter.capacity)

    try:
        db.add(new_shelter)
        db.commit()
        db.refresh(new_shelter)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Shelter already exists or violates a database constraint"#يوجد تعارض مع اسم مأوى موجود بالفعل أو ينتهك قيد قاعدة البيانات
        )
    return {"message": "Shelter created successfully", "shelter_id": new_shelter.shelter_id}
#Get/Shelters/{shelter_id}
@app.get("/shelters/{shelter_id}", status_code=200)
def get_shelter(shelter_id: int, db: Session = Depends(get_db)):
    shelter = db.query(Shelter).filter(Shelter.shelter_id == shelter_id).first()
    if not shelter:
        raise HTTPException(status_code=404, detail="Shelter not found")
    return shelter



#get /shelters/{name}
@app.get("/shelters/name/{name}", status_code=200)
def get_shelter_by_name(name: str, db: Session = Depends(get_db)):
    shelter = db.query(Shelter).filter(Shelter.name == name).first()
    if not shelter:
        raise HTTPException(status_code=404, detail="Shelter not found")
    return shelter


#POST /Shelters/{shelter_id}/needs
@app.post("/shelters/{shelter_id}/needs", status_code=201)
def create_need(shelter_id: int, need: NeedCreate, db: Session = Depends(get_db)):
    shelter = get_shelter(shelter_id, db)
    new_need = Need(
        shelter_id=shelter.shelter_id,
        description=need.description,
        category=need.category,
        quantity=need.quantity,
        unit=need.unit
    )
    try:
        db.add(new_need)
        db.commit()
        db.refresh(new_need)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Failed to create need"
        )
    return {"message": "Need created successfully", "need_id": new_need.need_id}


#GET /Shelters/{shelter_id}/needs
@app.get("/shelters/{shelter_id}/needs", status_code=200)
def get_needs(shelter_id: int, db: Session = Depends(get_db)):
    shelter = get_shelter(shelter_id, db)
    needs = db.query(Need).filter(Need.shelter_id == shelter.shelter_id).all()
    return needs

#GET /Shelters/{shelter_id}/needs/{need_id}
@app.get("/shelters/{shelter_id}/needs/{need_id}", status_code=200)
def get_need(shelter_id: int, need_id: int, db: Session = Depends(get_db)):
    shelter = get_shelter(shelter_id, db)
    need = db.query(Need).filter(Need.shelter_id == shelter.shelter_id, Need.need_id == need_id).first()
    if not need:
        raise HTTPException(status_code=404, detail="Need not found")
    return need

#Put/Shelters/{shelter_id}/needs/{need_id}
@app.put("/shelters/{shelter_id}/needs/{need_id}", status_code=200)
def update_need(shelter_id: int, need_id: int, need_update: NeedUpdate, db: Session = Depends(get_db)):
    shelter = get_shelter(shelter_id, db)
    need = db.query(Need).filter(Need.shelter_id == shelter.shelter_id, Need.need_id == need_id).first()
    if not need:
        raise HTTPException(status_code=404, detail="Need not found")
    
    # تحديث الحقول إذا تم تقديمها
    if need_update.description is not None:
        need.description = need_update.description
    if need_update.category is not None:
        need.category = need_update.category
    if need_update.quantity is not None:
        need.quantity = need_update.quantity
    if need_update.unit is not None:
        need.unit = need_update.unit
    
    try:
        db.commit()
        db.refresh(need)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Failed to update need"
        )
    
    return {"message": "Need updated successfully", "need_id": need.need_id}
   

@app.get("/health")
def home():
    return {"message": "Shelter Service is running"}







