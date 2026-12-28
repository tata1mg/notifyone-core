from tortoise import BaseDBAsyncClient


async def upgrade(db: BaseDBAsyncClient) -> str:
    # Include templates, such as a shared footer, belong to no event.
    return """
        ALTER TABLE "email_content" ALTER COLUMN "event_id" DROP NOT NULL;"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        DELETE FROM "email_content" WHERE "event_id" IS NULL;
        ALTER TABLE "email_content" ALTER COLUMN "event_id" SET NOT NULL;"""
