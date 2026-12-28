
from fastapi import FastAPI ,Depends ,HTTPException ,Header, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from auth_service.models import User
from database.database import get_db

from shelter_service.models import Shelter,Need, IdempotencyKey
from shelter_service.auth import get_current_user, require_roles, check_shelter_ownership
import hashlib
import json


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
@app.post("/shelters", status_code=201, dependencies=[Depends(require_roles("ADMIN", "SHELTER"))])
def create_shelter(shelter: ShelterCreate, current_user: dict = Depends(get_current_user),db: Session = Depends(get_db)):

    # 1. الحصول على معلومات المستخدم
    user_id = current_user["user_id"]
    role = current_user["role"]

    try:
        # 2. التحقق من المستخدم إذا كان SHELTER
        if role == "SHELTER_MANAGER":
            # قفل صف المستخدم لمنع إنشاء مأويين في نفس الوقت
            user = (
                db.query(User)
                .filter(User.user_id == user_id)
                .with_for_update()
                .first()
            )
            if not user:
                raise HTTPException(
                    status_code=404,
                    detail="User not found"
                )

            # منع المستخدم من إنشاء مأوى آخر
            if user.shelter_id is not None:
                raise HTTPException(
                    status_code=403,
                    detail="You already own a shelter"
                )

        name = shelter.name.strip()#لتجنب الفراغات الزائدة في الاسم
    # التحقق إذا كان الاسم موجوداً
        existing_shelter = db.query(Shelter).filter( Shelter.name == name).first()
        if existing_shelter:
            raise HTTPException(status_code=409, detail="Shelter with this name already exists")#يوجد تعارض مع اسم مأوى موجود بالفعل
        new_shelter = Shelter(name=name, location=shelter.location, capacity=shelter.capacity)

        db.add(new_shelter)
        db.flush()  # للحصول على معرف المأوى الجديد دون الحاجة إلى commit بعد
        if role == "SHELTER_MANAGER":#SHELTER_MANAGER يمكنه إنشاء مأوى واحد فقط، لذلك بعد إنشاء المأوى، نقوم بتحديث معرف المأوى في جدول المستخدمين
            user.shelter_id = new_shelter.shelter_id
        db.commit()
        db.refresh(new_shelter)
        return {"message": "Shelter created successfully", "shelter_id": new_shelter.shelter_id}
    
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Shelter already exists or violates a database constraint"#يوجد تعارض مع اسم مأوى موجود بالفعل أو ينتهك قيد قاعدة البيانات
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while creating the shelter"
        )
    
#Get/Shelters/{shelter_id}
@app.get("/shelters/{shelter_id}", status_code=200, dependencies=[Depends(check_shelter_ownership)])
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
@app.post(
    "/shelters/{shelter_id}/needs",
    status_code=201,
    dependencies=[Depends(check_shelter_ownership)]
)
def create_need(
    shelter_id: int,
    need: NeedCreate,
    response: Response,
    db: Session = Depends(get_db),
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    current_user: dict = Depends(get_current_user)
):

    # 1. التأكد من تطابق shelter_id
    if shelter_id != need.shelter_id:
        raise HTTPException(
            status_code=422,
            detail="Shelter ID in path and body do not match"
        )

    # 2. إنشاء Hash للطلب
    request_data = need.model_dump()

    request_hash = hashlib.sha256(
        json.dumps(request_data, sort_keys=True).encode()
    ).hexdigest()

    endpoint = f"/shelters/{shelter_id}/needs"

    # 3. البحث عن Idempotency Key
    existing = db.query(IdempotencyKey).filter(
        IdempotencyKey.user_id == current_user["user_id"],
        IdempotencyKey.endpoint == endpoint,
        IdempotencyKey.idempotency_key == idempotency_key
    ).first()

    if existing:

        if existing.request_hash != request_hash:
            raise HTTPException(
                status_code=409,
                detail="Idempotency key reused with different data"
            )

        response.status_code = existing.status_code
        return existing.response_body

    # 4. التحقق من وجود Shelter
    shelter = get_shelter(shelter_id, db)

    # 5. إنشاء Need
    new_need = Need(
        shelter_id=shelter.shelter_id,
        description=need.description,
        category=need.category,
        quantity=need.quantity,
        unit=need.unit
    )

    try:
        db.add(new_need)

        # 6. الحصول على need_id دون Commit
        db.flush()

        result = {
            "message": "Need created successfully",
            "need_id": new_need.need_id
        }

        # 7. حفظ Idempotency Key
        record = IdempotencyKey(
            idempotency_key=idempotency_key,
            user_id=current_user["user_id"],
            endpoint=endpoint,
            request_hash=request_hash,
            response_body=result,
            status_code=201
        )

        db.add(record)

        # 8. حفظ العمليتين معًا
        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Failed to create need or duplicate idempotency key"
        )

    return result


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
    if not need:#لو اختار معرف الحاجة ولم يتم العثور على الحاجة، سيتم رفع استثناء HTTPException مع رمز الحالة 404 (Not Found) ورسالة تفيد بأن الحاجة غير موجودة.
        raise HTTPException(status_code=404, detail="Need not found")
    return need

#Put/Shelters/{shelter_id}/needs/{need_id}
@app.put("/shelters/{shelter_id}/needs/{need_id}", 
         status_code=200, dependencies=[Depends(check_shelter_ownership)])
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







