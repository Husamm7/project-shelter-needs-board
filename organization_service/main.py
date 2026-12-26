from fastapi import FastAPI
try:
    from routes import router
except ImportError:
    from organization_service.routes import router

app = FastAPI(
    title="Organization Management Service",
    description="Microservice managing relief NGOs and donor organizations.",
    version="1.0.0"
)

app.include_router(router)

@app.get("/health")
def health_check():
    return {"service": "organization-service", "status": "healthy"}
