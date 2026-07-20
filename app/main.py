import os
import uuid
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from app.pipeline import run_pipeline
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Death Cause & Punishment RAG — Academic Demo")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/analyze")
async def analyze(file: UploadFile = File(...)):
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image.")

    ext = file.filename.split(".")[-1]
    saved_path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4()}.{ext}")

    with open(saved_path, "wb") as f:
        f.write(await file.read())

    try:
        results = await run_pipeline(saved_path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return JSONResponse(content={
        "disclaimer": (
            "All causes below are hypothetical/simulated for academic "
            "demo purposes only, not real forensic conclusions."
        ),
        "total_causes_found": len(results),
        "results": results,
    })