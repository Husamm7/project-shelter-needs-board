"""Failure experiment: stop RabbitMQ and measure Assignment Service response times.
Run from the repository root while db, rabbitmq and assignment_service are up.
Uses synthetic data only; run it on a test database."""
import os, statistics, subprocess, time, uuid
import httpx, jwt
from sqlalchemy import create_engine, text

URL = os.getenv("SERVICE_URL", "http://localhost:8003")
DB = os.getenv("DATABASE_URL", "postgresql+psycopg2://postgres:123456@localhost:5432/shelter_needs_db")
SECRET = os.environ["JWT_SECRET"]
STOP = os.getenv("STOP_CMD", "docker compose stop rabbitmq")
START = os.getenv("START_CMD", "docker compose start rabbitmq")
N = int(os.getenv("N", "100"))
engine = create_engine(DB)

def sql(query, **p):
    with engine.begin() as c:
        return c.execute(text(query), p).scalar()

def auth(role, **claims):
    token = jwt.encode({"sub": "1", "role": role, "exp": int(time.time()) + 3600, **claims}, SECRET, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}

run = uuid.uuid4().hex[:8]
shelter = sql("insert into shelters(name,location,capacity) values(:n,'test',100) returning shelter_id", n=f"exp-{run}")
org = sql("insert into organizations(name,contact_email) values(:n,:e) returning organization_id", n=f"exp-{run}", e=f"{run}@example.com")
org_user, manager = auth("ORGANIZATION", organization_id=org), auth("SHELTER", shelter_id=shelter)
client = httpx.Client(base_url=URL, timeout=10)

def timed(path, expected, **kw):
    start = time.perf_counter()
    r = client.post(path, **kw)
    ms = (time.perf_counter() - start) * 1000
    assert r.status_code == expected, (r.status_code, r.text)
    return ms, r.json()

def phase(name):
    create, approve = [], []
    for i in range(N):
        need = sql("insert into needs(shelter_id,description,category,quantity,unit) values(:s,'test','water',10,'l') returning need_id", s=shelter)
        ms, body = timed("/assignments", 201, json={"need_id": need}, headers={**org_user, "Idempotency-Key": f"{run}-{name}-{i}"})
        create.append(ms)
        approve.append(timed(f"/assignments/{body['assignment_id']}/approve", 200, headers=manager)[0])
    for label, values in (("create", create), ("approve", approve)):
        p95 = statistics.quantiles(values, n=100)[94]
        print(f"| {name} | {label} | {N} | {statistics.median(values):.1f} | {p95:.1f} |")

pending = lambda: sql("select count(*) from assignment_outbox where published_at is null")

def drain():
    start = time.time()
    while pending():
        assert time.time() - start < 600, "outbox did not drain"
        time.sleep(1)
    return time.time() - start

print("| phase | request | n | p50 ms | p95 ms |\n|---|---|---|---|---|")
phase("normal")
drain()
subprocess.run(STOP, shell=True, check=True, capture_output=True)
try:
    phase("broker_down")
    waiting = pending()
finally:
    subprocess.run(START, shell=True, check=True, capture_output=True)
print(f"\nEvents waiting in outbox while broker was down: {waiting}")
print(f"Seconds to publish all of them after restart: {drain():.0f}")
print(f"Events still pending: {pending()}\n")
print("| phase | request | n | p50 ms | p95 ms |\n|---|---|---|---|---|")
phase("recovered")
