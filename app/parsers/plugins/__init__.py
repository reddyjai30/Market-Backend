from app.parsers.plugins.base import ParserPlugin
from app.parsers.plugins.default import DefaultParserPlugin
from app.parsers.plugins.apparel import ApparelParserPlugin


def get_plugins() -> list[ParserPlugin]:
    return [
        ApparelParserPlugin(),
        DefaultParserPlugin(),
    ]
