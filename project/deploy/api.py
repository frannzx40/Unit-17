import os
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from serving import predict, SETTINGS, MODEL_CARD

app = FastAPI(title="FC Barcelona Scouting Valuation API", version="1.0.0")

API_KEY = os.getenv("FCB_SCOUTING_API_KEY", "fcb-dev-key-2026")

class PlayerFeatures(BaseModel):
    height_in_cm: float = Field(..., ge=140.0, le=220.0)
    highest_market_value_in_eur: float = Field(..., ge=10000.0, le=300000000.0)
    is_lefty: int = Field(..., ge=0, le=1)
    is_attack: int = Field(..., ge=0, le=1)

class PredictionRequest(BaseModel):
    players: list[PlayerFeatures] = Field(..., min_length=1)

@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL_CARD.get("model_name")}

@app.post("/predict")
def predict_endpoint(payload: PredictionRequest, x_api_key: str = Header(default=None)):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="API Key inválida o ausente")
    try:
        records = [p.model_dump() for p in payload.players]
        values = predict(records)
        return {
            "model": MODEL_CARD.get("model_name"),
            "predictions": [{SETTINGS["answer_name"]: v} for v in values]
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))