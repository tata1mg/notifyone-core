from app.framework.settings import CONFIG

from app.repositories.content_log import ContentLogRepository
from app.services import SubscribeNotificationRequest, SubscribeStatusUpdate
from app.services.email import EmailHandler
from app.services.sms import SMSHandler
from app.services.slack import SlackHandler
from app.services.push import PushHandler
from app.services.whatsapp import WhatsappHandler
from app.utilities.drivers import CustomJinjaEnvironment

from .options_routes import setup_options


async def subscribe_for_notification_requests(app, loop):
    await SubscribeNotificationRequest.setup_subscription()


async def subscribe_for_status_updates(app, loop):
    await SubscribeStatusUpdate.setup_subscription()


async def setup_notification_channel_handlers(app, loop):
    EmailHandler.setup()
    SMSHandler.setup()
    WhatsappHandler.setup()
    PushHandler.setup()
    SlackHandler.setup()


async def initialize_jinja_environment(app, loop):
    await CustomJinjaEnvironment.set_jinja_env()


async def setup_repositories(app, loop):
    ContentLogRepository.init(
        config=CONFIG.get("CONTENT_LOG", {}).get("S3")
    )


listeners = [
    (subscribe_for_notification_requests, "after_server_start"),
    (subscribe_for_status_updates, "after_server_start"),
    (setup_notification_channel_handlers, "after_server_start"),
    (initialize_jinja_environment, "after_server_start"),
    (setup_repositories, "after_server_start"),
    (setup_options, "before_server_start"),
]
