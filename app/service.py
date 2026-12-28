from app.framework import server
from app.framework.settings import CONFIG
from app.listeners import listeners
from app.middlewares import custom_response_middlewares
from app.routes import blueprint_group

if __name__ == "__main__":
    server.run(blueprint_group, listeners, CONFIG, custom_response_middlewares)
