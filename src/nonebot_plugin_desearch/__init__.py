from nonebot import get_plugin_config, on_command
from nonebot.adapters import Event, Message
from nonebot.params import CommandArg
from nonebot.permission import SUPERUSER
from nonebot.plugin import PluginMetadata

from .config import Config
from .search import search_web

__plugin_meta__ = PluginMetadata(
    name="Desearch",
    description="Search the web and return ranked source titles and links.",
    usage="Send /desearch <query> as a superuser. Use your bot's command prefix.",
    type="application",
    homepage="https://github.com/Desearch-ai/nonebot-plugin-desearch",
    config=Config,
    supported_adapters=None,
)

_config = get_plugin_config(Config)
command = on_command(
    "desearch", permission=SUPERUSER, force_whitespace=True, block=True
)


@command.handle()
async def handle_search(event: Event, args: Message = CommandArg()) -> None:
    query = args.extract_plain_text().strip()
    secret = _config.desearch_api_key
    api_key = secret.get_secret_value().strip() if secret is not None else ""
    if not query:
        reply = "Enter a search query after the desearch command."
    elif not api_key:
        reply = "Desearch needs an API key. Set DESEARCH_API_KEY and restart the bot."
    else:
        reply = await search_web(query, api_key)

    # Send a text segment so adapter-specific markup from search results stays text.
    await command.finish(event.get_message().get_segment_class().text(reply))
