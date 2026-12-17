"""FastAPI entry point for the support demo and its HTTP integration."""

import logging
from contextlib import ExitStack, asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID, uuid4

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from support.answers import Evidence, ModelAnswerer, ModelError
from support.retrieval import KnowledgeIndex, load_sections
from support.settings import PACKAGE_DIR, Settings
from support.tickets import RequestConflict, TicketStore

logger = logging.getLogger(__name__)
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1200)]
HandoffReason = Literal["no_evidence", "model_unavailable"]


class QuestionRequest(BaseModel):
    question: Question
    request_id: UUID | None = None


class Source(BaseModel):
    ref: str
    heading: str


class Answered(BaseModel):
    status: Literal["answered"] = "answered"
    answer: str
    source: Source


class Handoff(BaseModel):
    status: Literal["handoff"] = "handoff"
    ticket_id: UUID
    reason: HandoffReason


def create_app(settings: Settings | None = None, *, transport: httpx.BaseTransport | None = None):
    config = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(server: FastAPI):
        if bool(config.llm_model) != bool(config.llm_api_key):
            raise ValueError("Set both SUPPORT_LLM_MODEL and SUPPORT_LLM_API_KEY to use model mode.")
        server.state.knowledge = KnowledgeIndex(load_sections(config.knowledge_dir))
        server.state.tickets = TicketStore(config.ticket_db)
        with ExitStack() as resources:
            server.state.answerer = None
            if config.llm_model:
                client = resources.enter_context(httpx.Client(
                    base_url=config.llm_base_url,
                    headers={"Authorization": f"Bearer {config.llm_api_key}"},
                    timeout=10.0,
                    transport=transport,
                ))
                server.state.answerer = ModelAnswerer(client, config.llm_model)
            yield

    server = FastAPI(title="Pitay Support Assistant", version="0.1.0", lifespan=lifespan)

    @server.get("/health")
    def health():
        return {"status": "ok", "mode": "llm" if server.state.answerer else "offline"}

    @server.post("/api/v1/questions", response_model=Answered | Handoff)
    def ask(request: QuestionRequest):
        request_id = str(request.request_id or uuid4())
        tickets: TicketStore = server.state.tickets
        try:
            previous = tickets.find(request_id, request.question)
            if previous:
                return Handoff(ticket_id=previous["id"], reason=previous["reason"])
            sections = server.state.knowledge.search(request.question)
            reason: HandoffReason = "no_evidence"
            evidence = None
            if sections:
                try:
                    answerer = server.state.answerer
                    evidence = (
                        answerer.select(request.question, sections)
                        if answerer
                        else Evidence(sections[0], sections[0].text)
                    )
                except ModelError:
                    logger.warning("Model response unavailable or invalid")
                    reason = "model_unavailable"
            if evidence:
                return Answered(
                    answer=evidence.quote,
                    source=Source(ref=evidence.section.ref, heading=evidence.section.heading),
                )
            ticket = tickets.create(request_id, request.question, reason)
            return Handoff(ticket_id=ticket["id"], reason=ticket["reason"])
        except RequestConflict:
            raise HTTPException(status_code=409, detail="Request ID already used for another ticket.") from None

    server.mount("/", StaticFiles(directory=PACKAGE_DIR / "web", html=True), name="web")
    return server


app = create_app()
