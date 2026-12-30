from fastapi import FastAPI

from organization_service.routes import router

app = FastAPI(title="Organization Management Service", version="1.0.0")
app.include_router(router)


@app.get("/health")
def health_check():
    return {"service": "organization-service", "status": "healthy"}
