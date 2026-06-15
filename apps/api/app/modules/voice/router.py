from fastapi import APIRouter, UploadFile, File

router = APIRouter()

@router.post("/transcribe")
async def transcribe_audio(file: UploadFile = File(...)):
    return {"text": "", "status": "not_implemented"}

@router.post("/synthesize")
async def synthesize_speech():
    return {"audio_url": "", "status": "not_implemented"}
