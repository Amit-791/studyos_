"""App entry point. Run with:  uvicorn main:app --reload"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import models  # noqa: F401  (makes sure the tables are registered before create_all)
from account import router as profile_router
from auth import router as auth_router
from cgpa import router as cgpa_router
from calendar_export import router as calendar_router
from config import ALLOWED_ORIGINS
from courses import router as courses_router
from curriculum_routes import router as curriculum_router
from database import Base, engine
from db_migrate import run_migrations
from graph import router as graph_router
from plan import router as plan_router
from semesters import router as semesters_router
from shared import router as shared_router
from studylog import router as studylog_router
from tasks import router as tasks_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("TESTING") == "1":
        Base.metadata.create_all(bind=engine)  # tests build their own throwaway tables
    else:
        run_migrations()  # creates or updates the tables
    yield


app = FastAPI(title="StudyOS API", version="0.3.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(semesters_router)
app.include_router(courses_router)
app.include_router(tasks_router)
app.include_router(cgpa_router)
app.include_router(plan_router)
app.include_router(graph_router)
app.include_router(calendar_router)
app.include_router(studylog_router)
app.include_router(shared_router)
app.include_router(curriculum_router)


@app.get("/health")
def health():
    return {"status": "ok"}
