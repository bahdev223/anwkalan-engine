"""HTTP adapter for the extracted deterministic policy."""
from typing import Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from . import __version__
from .pedagogy import decide_next_action
from .science import ScienceContractError, catalogue, compile_component

app = FastAPI(title="ANW KALAN Engine", version=__version__)

class Candidate(BaseModel):
    id: int
    capability: str = Field(max_length=128)
    difficulty: int = 1

class DecisionRequest(BaseModel):
    outcome: Literal["failure", "success"]
    phase: str = Field(default="independent_practice", max_length=128)
    mastery: float = Field(default=0, ge=0, le=1)
    confidence: float = Field(default=0, ge=0, le=1)
    consecutive_failures: int = Field(default=0, ge=0)
    progression_status: str = Field(default="LEARNING", max_length=128)
    last_error: str = Field(default="", max_length=128)
    current_activity: int | None = None
    current_capability: str = Field(default="", max_length=128)
    available_activities: list[Candidate] = Field(default_factory=list, max_length=500)
    offline: bool = False

@app.get("/health/live")
def live() -> dict:
    return {"status": "ok", "service": "engine", "version": __version__}

@app.get("/health/ready")
def ready() -> dict:
    return {"status": "ready", "capabilities": ["learning_decision"], "policy_version": "primary-mali-v1", "extraction_complete": False}

@app.post("/v1/pedagogy/decide")
def decide(request: DecisionRequest) -> dict:
    return decide_next_action(request.model_dump())


# Author preview only. The deployment adapter must enforce transport size,
# access control and rate limits. No student attempt or official grade is written.
class SciencePreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    component: dict
    overrides: dict = Field(default_factory=dict, max_length=12)


@app.get("/v1/science/catalogue")
def science_catalogue() -> dict:
    return catalogue()


@app.post("/v1/science/compile")
def science_compile(request: SciencePreviewRequest) -> dict:
    try:
        return compile_component(request.component, request.overrides)
    except ScienceContractError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
