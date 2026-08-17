"""GraphGenie FastAPI application entrypoint."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import get_settings
from app.db.models import get_conn
from app.rag.kb_seed import all_documents
from app.rag.store import get_store


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="GraphGenie PoC", version="1.0.0",
                  description="AI Scientific & Business Content Authoring and Assurance (PoC). "
                              "All demo content is synthetic/illustrative.")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"], allow_credentials=True,
        allow_methods=["*"], allow_headers=["*"],
    )
    app.include_router(router)

    @app.on_event("startup")
    def _startup() -> None:  # pragma: no cover
        get_conn()             # init SQLite
        # Build the KB vector index on first run / fresh clone (when the store
        # is empty) so retrieval works without a manual reseed. Idempotent: a
        # populated store (data/vector_store.json) is left untouched.
        store = get_store()
        if not store.is_populated():
            store.seed(all_documents())

    @app.get("/")
    def root() -> dict:
        return {"name": "GraphGenie PoC", "docs": "/docs", "health": "/api/health"}

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=s.host, port=s.port, reload=False)