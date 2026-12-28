"""Publishing to and consuming from one SQS queue."""
import logging

from app.framework.aws import create_client

logger = logging.getLogger()

ATTEMPTS = 3
WAIT_SECONDS = 5


class SQSQueue:

    def __init__(self, config: dict):
        self._config = config
        self._client = None
        self._queue_url = None

    async def connect(self, queue_name: str):
        self._client = await create_client("sqs", self._config)
        self._queue_url = (await self._client.get_queue_url(QueueName=queue_name))["QueueUrl"]

    async def send(self, body: str, attributes: dict = None) -> bool:
        """:return: False if every attempt failed."""
        if ".fifo" in self._queue_url:
            raise Exception("message_group_id is required to publish to a FIFO queue")
        for attempt in range(ATTEMPTS):
            try:
                await self._client.send_message(
                    QueueUrl=self._queue_url, MessageBody=body, MessageAttributes=attributes or {})
                return True
            except Exception as error:
                if "RequestTooLong" in str(error):
                    raise
                logger.info("Publishing to SQS failed, attempt %s: %s", attempt + 1, error)
        return False

    async def receive(self, max_messages: int) -> list:
        response = await self._client.receive_message(
            QueueUrl=self._queue_url, WaitTimeSeconds=WAIT_SECONDS, MaxNumberOfMessages=max_messages,
            AttributeNames=["All"], MessageAttributeNames=["All"])
        return response.get("Messages") or []

    async def delete(self, receipt_handle: str):
        await self._client.delete_message(QueueUrl=self._queue_url, ReceiptHandle=receipt_handle)

    async def message_count(self) -> str:
        response = await self._client.get_queue_attributes(
            QueueUrl=self._queue_url, AttributeNames=["ApproximateNumberOfMessages"])
        return response["Attributes"]["ApproximateNumberOfMessages"]

    async def close(self):
        if self._client:
            await self._client.close()
