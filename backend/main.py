import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.database import Base, engine, SessionLocal
from app.core.rate_limit import RateLimitExceededError
from app.services.seed_data import seed_database

# Routers
from app.api.auth import router as auth_router
from app.api.resumes import router as resumes_router
from app.api.jobs import router as jobs_router
from app.api.analysis import router as analysis_router
from app.api.ai import router as ai_router
from app.api.reports import router as reports_router
from app.api.dashboard import router as dashboard_router
from app.api.recruiter import router as recruiter_router
from app.api.billing import router as billing_router
from app.api.copilot import router as copilot_router

# Initialize tables
Base.metadata.create_all(bind=engine)

# Auto seed database on startup
try:
    with SessionLocal() as db:
        seed_database(db)
except Exception as e:
    print(f"Warning: Initial database seeding encountered an issue: {e}")

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Enterprise-grade AI-powered ATS Resume Analyzer and Optimization SaaS",
    version="1.0.0"
)

# Enable CORS for Next.js frontend
base_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]
cors_origins = list(dict.fromkeys(base_origins + settings.parsed_cors_origins))


app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def attach_rate_limit_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    headers = getattr(request.state, "rate_limit_headers", None)
    if headers:
        for header_name, header_val in headers.items():
            if header_name not in response.headers:
                response.headers[header_name] = header_val
    return response

# Include Routers
app.include_router(auth_router, prefix="/api")
app.include_router(resumes_router, prefix="/api")
app.include_router(jobs_router, prefix="/api")
app.include_router(analysis_router, prefix="/api")
app.include_router(ai_router, prefix="/api")
app.include_router(reports_router, prefix="/api")
app.include_router(dashboard_router, prefix="/api")
app.include_router(recruiter_router, prefix="/api")
app.include_router(billing_router, prefix="/api")
app.include_router(copilot_router, prefix="/api")


@app.exception_handler(RateLimitExceededError)
async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceededError):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "error": "rate_limit_exceeded",
            "retry_after": exc.retry_after,
        },
        headers=dict(exc.headers or {}),
    )


@app.get("/")
def root():
    return {
        "app": "ResumeIQ AI — AI-Powered ATS Resume Analyzer",
        "status": "online",
        "docs_url": "/docs",
        "version": "1.0.0"
    }

@app.get("/health")
def health():
    return {"status": "healthy", "service": "ResumeIQ Backend"}

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    host = os.getenv("HOST", "0.0.0.0")
    reload = os.getenv("ENVIRONMENT", "development").strip().lower() != "production"
    uvicorn.run("main:app", host=host, port=port, reload=reload)

