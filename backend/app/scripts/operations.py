"""处理商城待办理订单、承保机构结果和人工客服请求。"""

import argparse
import asyncio
import json
from pathlib import Path
from uuid import UUID

from app.infra.database import AsyncSessionFactory, close_database
from app.modules.claims.schemas import ClaimRecordData
from app.modules.claims.service import ClaimService
from app.modules.human_handoff.schemas import HandoffResponse
from app.modules.human_handoff.service import HandoffService
from app.modules.orders.repository import OrderRepository
from app.modules.orders.schemas import OrderResponse
from app.modules.policies.schemas import OrderResultRecord
from app.modules.policies.service import PolicyService


async def run(args: argparse.Namespace) -> None:
    try:
        async with AsyncSessionFactory() as session:
            match args.action:
                case "list-orders":
                    result = [OrderResponse.model_validate(row).model_dump(mode="json")
                              for row in await OrderRepository(session).list_submitted()]
                case "record-order":
                    order = OrderResultRecord.model_validate_json(args.file.read_text(encoding="utf-8-sig"))
                    policy = await PolicyService(session).record_order_result(order)
                    result = {"order_id": str(order.order_id), "policy_id": str(policy.id) if policy else None}
                case "record-claim":
                    claim = ClaimRecordData.model_validate_json(args.file.read_text(encoding="utf-8-sig"))
                    await ClaimService(session).record_status(claim)
                    result = {"claim_number": claim.claim_number}
                case "list-handoffs":
                    result = [HandoffResponse.model_validate(row).model_dump(mode="json") | {"user_id": row.user_id}
                              for row in await HandoffService(session).list_pending()]
                case "update-handoff":
                    await HandoffService(session).update_status(args.request_id, args.status)
                    result = {"request_id": str(args.request_id), "status": args.status}
        print(json.dumps(result, ensure_ascii=False))
    finally:
        await close_database()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("list-orders", help="查看已提交或办理中的订单")
    actions.add_parser("list-handoffs", help="查看待处理的人工客服请求")
    for action in ("record-order", "record-claim"):
        actions.add_parser(action).add_argument("file", type=Path, help="承保机构确认的业务结果 JSON")
    handoff = actions.add_parser("update-handoff", help="更新人工客服请求状态")
    handoff.add_argument("request_id", type=UUID)
    handoff.add_argument("status", choices=("in_progress", "resolved"))
    asyncio.run(run(parser.parse_args()))
