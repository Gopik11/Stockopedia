from pydantic import BaseModel, Field


class ModuleGuide(BaseModel):
    key: str
    title: str
    what_it_does: str
    why_it_matters: str
    how_to_interpret: str
    high_low_implications: str
    limitations: str


class ModuleGuidesResponse(BaseModel):
    modules: list[ModuleGuide]
    disclaimer: str


class AskQuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class AskQuestionResponse(BaseModel):
    question: str
    answer: str
    disclaimer: str
