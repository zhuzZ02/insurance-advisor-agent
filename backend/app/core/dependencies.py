from typing import Annotated

from fastapi import Header

# 与现有网关约定一致，由接入层传递已识别的用户 ID。
CurrentUserId = Annotated[int, Header(alias="x-user-id", gt=0, le=2**63 - 1)]
