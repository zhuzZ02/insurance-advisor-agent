"""通过应用 ASGI 接口冒烟验证智能客服流程。使用脚本模型、内存检查点和数据夹具。"""

import asyncio
import json
import os
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver


class ScriptedModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def tool_call(name: str, args: dict) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"id": uuid4().hex, "name": name, "args": args}])


def event_data(response, name: str) -> list:
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    events = []
    for block in response.text.replace("\r\n", "\n").split("\n\n"):
        lines = block.splitlines()
        if f"event: {name}" in lines:
            events.extend(json.loads(line.removeprefix("data: ")) for line in lines if line.startswith("data: "))
    return events


def assert_done(response, *, interrupted: bool = False) -> None:
    assert event_data(response, "done") == ["[DONE]"]
    assert not event_data(response, "error"), response.text
    assert bool(event_data(response, "interrupt")) == interrupted, response.text
    if not interrupted:
        assert event_data(response, "message"), response.text


async def run() -> None:
    with ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ, {
            "APP_NAME": "客服离线检查", "DEEPSEEK_API_KEY": "offline", "MINERU_TOKEN": "offline",
            "DB_PASSWORD": "offline", "LOGGING_LEVEL": "CRITICAL",
        }))
        stack.enter_context(patch("langchain.chat_models.init_chat_model", return_value=MagicMock()))

        from app.agents.orchestrator import init_insurance_orchestrator
        from app.agents.schemas import RouteResult
        from app.agents import intent_router
        from app.infra.database import get_session
        from app.main import app
        from app.modules.product.models import Product

        product = Product(
            id=1, name="离线演示产品", category="accident", insurer="演示机构", status="active",
            clause_name="demo-accident.pdf",
        )
        section = SimpleNamespace(id=uuid4(), clause_name=product.clause_name, section_path=["2.4 保险期间"],
                                  content="除另有约定外，保险期间为 1 年，以保险单载明的起讫时间为准。")
        plan = {"plan_name": "离线方案", "items": [{"product_id": 1}]}
        advice_model = ScriptedModel(responses=[
            tool_call("query_product_clause", {"product_id": 1, "query": "保障多久"}), AIMessage("已取得条款"),
            tool_call("query_premium", {"product_id": 1}), AIMessage("已取得计价模板"),
            tool_call("save_insurance_plan", {"plan": plan}), AIMessage("确认流程结束"),
            tool_call("save_insurance_plan", {"plan": plan}), AIMessage("确认流程结束"),
            tool_call("query_candidate_products", {"categories": ["accident"]}), AIMessage("已取得候选产品"),
        ])
        claim_model = ScriptedModel(responses=[tool_call("query_claim_context", {}), AIMessage("没有保单记录")])
        stack.enter_context(patch("app.agents.insurance_advisor.init_chat_model", return_value=advice_model))
        stack.enter_context(patch("app.agents.claim_advisor.init_chat_model", return_value=claim_model))
        intent_router.intent_router.model.ainvoke = AsyncMock(side_effect=[
            RouteResult(intent=intent, reason="脚本输入") for intent in (
                "fallback", "recommendation_plan", "recommendation_plan", "claim",
                "recommendation_plan", "recommendation_plan", "recommendation_plan",
            )
        ])

        session_factory = MagicMock()
        session_factory.return_value.__aenter__.return_value = MagicMock()
        stack.enter_context(patch("app.agents.tools.AsyncSessionFactory", session_factory))
        stack.enter_context(patch("app.agents.orchestrator.AsyncSessionFactory", session_factory))
        find_product = stack.enter_context(patch("app.modules.product.repository.ProductRepository.find_by_id",
                                                 AsyncMock(return_value=product)))
        stack.enter_context(patch("app.modules.product.repository.ProductRepository.find_active_by_ids",
                                  AsyncMock(return_value=[product])))
        candidates = stack.enter_context(patch("app.modules.product.repository.ProductRepository.find_limited_by_category",
                                              AsyncMock(side_effect=[RuntimeError("离线故障注入"), [product]])))
        fake_retriever = SimpleNamespace(retrieve=AsyncMock(return_value=[section]))
        stack.enter_context(patch("app.rag.get_retriever", return_value=fake_retriever))
        policy_list = stack.enter_context(patch("app.modules.policies.repository.PolicyRepository.list_by_user",
                                               AsyncMock(return_value=[])))
        handoff = stack.enter_context(patch("app.modules.human_handoff.repository.HandoffRepository.record",
                                           AsyncMock(return_value=SimpleNamespace(id=uuid4(), status="pending"))))
        stack.enter_context(patch("app.modules.insurance_plan.repository.InsurancePlanRepository.find_owned",
                                  AsyncMock(return_value=None)))
        stack.enter_context(patch("app.modules.insurance_plan.repository.InsurancePlanRepository.user_exists",
                                  AsyncMock(return_value=True)))

        async def save_plan(user_id, data, plan_id):
            assert user_id == 1 and data.items[0].product_name == product.name
            return SimpleNamespace(id=plan_id)

        create_plan = stack.enter_context(patch("app.modules.insurance_plan.repository.InsurancePlanRepository.create",
                                                AsyncMock(side_effect=save_plan)))

        thread_ids = set()

        async def find_owned(thread_id, user_id, **kwargs):
            return SimpleNamespace(id=thread_id) if thread_id in thread_ids and user_id == 1 else None

        stack.enter_context(patch("app.modules.chat_threads.repository.ChatThreadRepository.find_owned",
                                  AsyncMock(side_effect=find_owned)))

        async def stub_session():
            yield MagicMock()

        stack.enter_context(patch.dict(app.dependency_overrides, {get_session: stub_session}))
        app.state.agent = init_insurance_orchestrator(InMemorySaver())
        workflows = []
        tool_count = 0
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://offline", headers={"x-user-id": "1"}) as client:
            async def chat(message: str):
                thread_id = uuid4()
                thread_ids.add(thread_id)
                response = await client.post("/api/v1/chat", json={"thread_id": str(thread_id), "message": message})
                return str(thread_id), response

            async def history(thread_id):
                response = await client.get(f"/api/v1/chat-threads/{thread_id}/messages")
                assert response.status_code == 200, response.text
                return response.json()

            async def tool_result(thread_id, name):
                config = {"configurable": {"thread_id": thread_id}}
                snapshot = await app.state.agent.aget_state(config)
                result, = (message for message in snapshot.values["messages"] if isinstance(message, ToolMessage))
                assert result.name == name and result.status == "success", result
                return result

            _, response = await chat("你好")
            assert_done(response)
            assert "保险顾问" in "".join(event_data(response, "message"))
            workflows.append("寒暄")

            _, response = await chat("这个怎么弄？")
            assert_done(response)
            assert "请告诉我" in "".join(event_data(response, "message"))
            workflows.append("兜底")

            _, response = await chat("请转人工")
            assert_done(response)
            assert event_data(response, "additional_info")[0]["status"] == "pending"
            handoff.assert_awaited_once()
            workflows.append("转人工")

            thread_id, response = await chat("产品 1 的保险期间是多久？")
            assert_done(response)
            sources = event_data(response, "additional_info")[0]["sources"]
            assert len(sources) == 1 and sources[0]["id"] == str(section.id)
            assert (await history(thread_id))["messages"][-1]["sources"] == sources
            fake_retriever.retrieve.assert_awaited_once_with("保障多久", 3, 1)
            result = await tool_result(thread_id, "query_product_clause")
            assert result.artifact["sources"] == sources
            workflows.append("条款引用与历史回显")
            tool_count += 1

            thread_id, response = await chat("查产品 1 的报价需要哪些字段？")
            assert_done(response)
            assert find_product.await_count == 2
            template = json.loads((await tool_result(thread_id, "query_premium")).content)
            assert template["product_id"] == 1 and template["parameters_schema"]
            workflows.append("查询计价字段")
            tool_count += 1

            thread_id, response = await chat("查询我的理赔记录")
            assert_done(response)
            policy_list.assert_awaited_once_with(1)
            assert json.loads((await tool_result(thread_id, "query_claim_context")).content) == {"policies": []}
            workflows.append("理赔入口定位保单（空列表）")
            tool_count += 1

            for decision in ("approve", "reject"):
                writes_before = create_plan.await_count
                writes_after = writes_before + (decision == "approve")
                thread_id, response = await chat("保存这份方案")
                assert_done(response, interrupted=True)
                pending, = event_data(response, "interrupt")
                assert pending["data"]["plan"]["items"][0]["product_name"] == product.name
                assert (await history(thread_id))["pending_interrupts"] == [pending]
                assert create_plan.await_count == writes_before
                payload = {"thread_id": thread_id, "interrupt_id": pending["interrupt_id"], "decision": decision}
                assert_done(await client.post("/api/v1/chat/resume", json=payload))
                assert create_plan.await_count == writes_after
                result = json.loads((await tool_result(thread_id, "save_insurance_plan")).content)
                if decision == "approve":
                    assert result["plan_id"] == str(create_plan.await_args.args[2])
                else:
                    assert result == {"message": "用户已拒绝保存，方案未写入"}
                assert (await history(thread_id))["pending_interrupts"] == []
                replay = await client.post("/api/v1/chat/resume", json=payload)
                assert replay.status_code == 409 and create_plan.await_count == writes_after
                workflows.append(f"恢复方案确认 {decision}")
                tool_count += 1

            thread_id, response = await chat("查询意外险候选产品")
            assert event_data(response, "error")[0]["code"] == "CHAT_FAILED"
            assert event_data(response, "done") == ["[DONE]"]
            assert_done(await client.post("/api/v1/chat/retry", json={"thread_id": thread_id}))
            assert candidates.await_count == 2
            products = json.loads((await tool_result(thread_id, "query_candidate_products")).content)
            assert [item["id"] for item in products] == [1]
            assert (await client.post("/api/v1/chat/retry", json={"thread_id": thread_id})).status_code == 409
            workflows.append("异常任务重试")
            tool_count += 1

        print(f"覆盖 {len(workflows)} 条流程：{'、'.join(workflows)}")
        print(f"工具逻辑用例 {tool_count}/6 通过（候选产品工具首次调用故障注入，重试成功）")
        print("会话恢复 3/3 通过（批准、拒绝、故障重试，均使用内存检查点）")


if __name__ == "__main__":
    asyncio.run(run())
