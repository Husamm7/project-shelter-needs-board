import os
import time
import requests
import pytest
import os
import uuid
import requests


ASSIGNMENT_URL = os.getenv(
    "ASSIGNMENT_URL",
    "http://localhost:8002"
)

SHELTER_URL = os.getenv(
    "SHELTER_URL",
    "http://localhost:8001"
)

#ساستخدم حساب admin لعمل لااختبارات 3
SHELTER_ID = int(os.getenv("TEST_SHELTER_ID", "2"))#للاختبار هل شغال ال rebbitmq

TOKEN = os.getenv("TEST_JWT_TOKEN", "")##للاختبار هل شغال ال rebbitmq

TEST_ORGANIZATION_ID = int(
    os.getenv("TEST_ORGANIZATION_ID", "1")
)


def wait_for_status(need_id, expected_status, timeout=15):#الانتظار حتى تتغير حالة Need إلى الحالة المطلوبة، أو تنتهي مهلة الانتظار.
#expected_status :	الحالة التي نتوقع الوصول إليها
#need_id	رقم الاحتياج الذي نريد فحصه #timeout	أقصى مدة انتظار بالثواني، والافتراضي 15    
    start = time.time()#تسجيل وقت بداية

    while time.time() - start < timeout:#استمر في تنفيذ الحلقة ما دامت المدة المنقضية أقل من 15 ثانية.

        response = requests.get(
           f"{SHELTER_URL}/shelters/{SHELTER_ID}/needs/{need_id}",
            timeout=5
        )#هنا نرسل HTTP GET إلى Shelter Service #الهدف هو الحصول على بيانات الاحتياج

        response.raise_for_status()#التحقق من نجاح طلب HTTP #إذا كان هناك خطأ HTTP، فإن الدالة تتوقف باستثناء ما لم تتم معالجته. 
        
        current_status = response.json()["status"]

        print(f"Current Need status: {current_status}")

        if current_status== expected_status:# التحقق من حالة Need
            return True

        time.sleep(1)#الانتظار ثانية واحدة لأن الـ Consumer قد يحتاج وقتًا لمعالجة الرسالة وتحديث PostgreSQL

    return False




SHELTER_URL = os.getenv(
    "SHELTER_URL",
    "http://localhost:8001"
)




def create_test_need():#انشاء احتياج لعمل اختبار

    unique_id = uuid.uuid4().hex[:8]

    test_need = {
        "shelter_id": SHELTER_ID,
        "description": f"Integration Test Need {unique_id}",
        "category": "Food",
        "quantity": 10,
        "unit": "kg"
    }

    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Idempotency-Key": str(uuid.uuid4())
    }

    response = requests.post(
        f"{SHELTER_URL}/shelters/{SHELTER_ID}/needs",
        json=test_need,
        headers=headers,
        timeout=10
    )

    response.raise_for_status()#سيفحص الاستجابو اذا في خلل ام لا  سيرفع exception في حالة حدوث خطا لم يعالج

    need_id = response.json()["need_id"]

    print(f"Test Need created successfully: {need_id}")

    return need_id

def create_test_assignment(need_id):

    response = requests.post(
        f"{ASSIGNMENT_URL}/assignments",
        json={
            "need_id": need_id,
            "organization_id": TEST_ORGANIZATION_ID
        },
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Idempotency-Key": str(uuid.uuid4())
        },
        timeout=10
    )

    response.raise_for_status()

    assignment_id = response.json()["assignment_id"]

    assert response.json()["status"] == "PENDING"

    return assignment_id

def approve_test_assignment(assignment_id):#موافقة على assignment لاطلاق حدث

    response = requests.post(
        f"{ASSIGNMENT_URL}/assignments/{assignment_id}/approve",
        headers={
            "Authorization": f"Bearer {TOKEN}"
        },
        timeout=10
    )

    response.raise_for_status()

    assert response.json()["status"] == "ASSIGNED"

def test_publisher_consumer_integration():

    # 1. إنشاء Need تجريبي
    need_id = create_test_need()

    # 2. التأكد من الحالة الأولية
    assert wait_for_status(
        need_id,
        "OPEN"
    )#كلمة assert تُستخدم للتحقق من أن شرطًا معينًا صحيح.

    # 3. إنشاء Assignment
    assignment_id = create_test_assignment(need_id)

    # 4. الموافقة على Assignment
    approve_test_assignment(assignment_id)

    # 5. انتظار معالجة Consumer للحدث
    assert wait_for_status(
        need_id,
        "ASSIGNED",
        timeout=30 ),"Consumer did not update Need status"

    print("Publisher-Consumer integration test PASSED")
