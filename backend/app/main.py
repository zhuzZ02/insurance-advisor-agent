import sys
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

# 兼容直接运行 python app/main.py。
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.agents.orchestrator import init_insurance_orchestrator
from app.core.config import settings
from app.core.exceptions import ApplicationError
from app.core.logging import configure_logging, get_logger
from app.infra.checkpointer import close_checkpointer, init_checkpointer
from app.infra.database import check_database, close_database
from app.modules.chat.router import router as chat_router
from app.modules.chat_threads.router import router as chat_thread_router
from app.modules.claims.router import router as claims_router
from app.modules.human_handoff.router import router as handoff_router
from app.modules.insurance_plan.router import router as insurance_plan_router
from app.modules.orders.router import router as order_router
from app.modules.policies.router import router as policy_router
from app.modules.pricing.router import router as pricing_router
from app.modules.product.router import router as product_router
from app.rag import close_rag, init_rag

configure_logging(settings.logging.level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"【{settings.app.name}】应用启动中")
    async with AsyncExitStack() as resources:
        resources.push_async_callback(close_database)
        await check_database()
        resources.push_async_callback(close_checkpointer)
        checkpointer = await init_checkpointer()
        resources.callback(close_rag)
        init_rag()
        app.state.agent = init_insurance_orchestrator(checkpointer)
        yield


app = FastAPI(title=settings.app.name, debug=settings.app.debug, lifespan=lifespan)

for router in (product_router, pricing_router, insurance_plan_router, order_router, policy_router,
               claims_router, chat_thread_router, chat_router, handoff_router):
    app.include_router(router)


@app.get("/health", summary="健康检测接口")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.exception_handler(ApplicationError)
async def handle_application_error(request: Request, exc: ApplicationError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"code": exc.code, "message": exc.message})


if __name__ == "__main__":
    uvicorn.run(
        app, host=settings.app.host, port=settings.app.port, reload=False,
        loop="asyncio:SelectorEventLoop" if sys.platform == "win32" else "auto",
    )
