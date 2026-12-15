from fastapi import FastAPI

from app.routers import admin, public

app = FastAPI(title="API clubs de foot (marque blanche)", version="1.0.0")
app.include_router(public.router)
app.include_router(admin.router)


@app.get("/health", include_in_schema=False)
def health():
    return {"status": "ok"}
