# Desearch for NoneBot 2

Use `/desearch` in chat to look up web sources. The bot replies with up to
three ranked page titles and links.

## Install

Run this in your existing NoneBot 2 project after the plugin appears in the
NoneBot store. Activate the project's Python environment first.

```shell
nb plugin install nonebot-plugin-desearch
```

To install directly from PyPI once the package is available:

```shell
python -m pip install nonebot-plugin-desearch==0.1.0
```

When installing directly, enable the plugin in your project's `pyproject.toml`.
Add the entry to the existing `[tool.nonebot.plugins]` table if it already exists.
NB-CLI registers the entry automatically when you use its install command.

```toml
[tool.nonebot.plugins]
nonebot-plugin-desearch = ["nonebot_plugin_desearch"]
```

## Configure

1. Create an API key in the [Desearch Console](https://console.desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=2026-12-nonebot-plugin-desearch).
2. Set `DESEARCH_API_KEY` in the bot process environment using your hosting
   environment or secret manager. Keep it out of NoneBot `.env` files, which
   NoneBot can include in debug logs.
3. Set `SUPERUSERS` to the operator IDs for your adapter. To use `/` as the
   command prefix, include it in `COMMAND_START`. For example, in `.env`:

   ```dotenv
   SUPERUSERS=["123456789"]
   COMMAND_START=["/"]
   ```

4. Restart the bot after changing its configuration.

## Use

A configured superuser can send `/desearch NoneBot 2 plugin documentation`.
Replace `/` with a prefix from your `COMMAND_START` setting if your bot uses a
different prefix. The reply appears in the chat where the command was invoked.

Each nonempty superuser query requests 10 search results from the Desearch Search
API, and the bot displays up to three. Search usage is metered separately on the
account that owns the API key. See [Desearch API pricing](https://www.desearch.ai/pricing?utm_source=github&utm_medium=referral&utm_campaign=2026-12-nonebot-plugin-desearch).

## Uninstall

From the same project environment, run:

```shell
nb plugin uninstall nonebot-plugin-desearch
```

If you installed the package directly, remove its entry from
`[tool.nonebot.plugins]` and run:

```shell
python -m pip uninstall -y nonebot-plugin-desearch
```

Remove the plugin's `DESEARCH_API_KEY` setting if the bot no longer uses it, then
restart the bot.

## Support

For plugin or API help, contact [Desearch Support](https://www.desearch.ai/contact?utm_source=github&utm_medium=referral&utm_campaign=2026-12-nonebot-plugin-desearch).
Include the plugin version, adapter and a brief description. Keep API keys out of
your report.
