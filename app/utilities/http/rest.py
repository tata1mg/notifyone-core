import asyncio
from typing import Any, Dict

from urllib import parse as urlparse

from app.framework import http
from app.framework.exceptions import HTTPRequestException
from app.service_clients.publisher import Publisher, PublishResult, OperatorDetails
from app.constants import NotificationRequestLogStatus


class RestApiClientWrapper(Publisher):
    def __init__(self, host: str, endpoint: str, method: str):
        self._host = host
        self._endpoint = endpoint
        self._method = method

    async def publish(self, payload: Dict[str, Any]) -> PublishResult:
        url = urlparse.urljoin(self._host, self._endpoint)
        try:
            status, data = await http.request(
                self._method, url, headers={"content-type": "application/json"}, data=payload)
        except asyncio.TimeoutError:
            raise HTTPRequestException({"message": "Inter service request timeout error"}, 408)
        except Exception as error:
            raise HTTPRequestException({"message": str(error)})
        if status == 200:
            publish_result = PublishResult(
                is_success=True,
                status=NotificationRequestLogStatus.SUCCESS,
                message=data.get("message"),
                operator_details=OperatorDetails(
                    name=data.get("operator", {}).get("name", "UNKNOWN"),
                    event_id=data.get("operator", {}).get("event_id", ""),
                ),
            )
        else:
            publish_result = PublishResult(
                is_success=False,
                status=NotificationRequestLogStatus.FAILED,
                message=data.get("error", {}).get("message")
                or "Something went wrong",
            )
        return publish_result
