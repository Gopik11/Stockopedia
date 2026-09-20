from fastapi import APIRouter, Depends

from app.auth.dependencies import get_current_user
from app.onboarding import service
from app.onboarding.content import DISCLAIMER, get_module_guides
from app.onboarding.schemas import AskQuestionRequest, AskQuestionResponse, ModuleGuide, ModuleGuidesResponse

router = APIRouter(prefix="/onboarding", tags=["onboarding"], dependencies=[Depends(get_current_user)])


@router.get("/guides", response_model=ModuleGuidesResponse)
def guides() -> ModuleGuidesResponse:
    return ModuleGuidesResponse(
        modules=[ModuleGuide(**module) for module in get_module_guides()], disclaimer=DISCLAIMER
    )


@router.post("/ask", response_model=AskQuestionResponse)
def ask(payload: AskQuestionRequest) -> AskQuestionResponse:
    answer = service.answer_question(payload.question)
    return AskQuestionResponse(question=payload.question, answer=answer, disclaimer=DISCLAIMER)
