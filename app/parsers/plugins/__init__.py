from app.parsers.plugins.base import ParserPlugin
from app.parsers.plugins.default import DefaultParserPlugin
from app.parsers.plugins.apparel import ApparelParserPlugin
from app.parsers.plugins.retailers import (
    AmazonParserPlugin,
    TargetParserPlugin,
    WalmartParserPlugin,
)


def get_plugins() -> list[ParserPlugin]:
    return [
        AmazonParserPlugin(),
        WalmartParserPlugin(),
        TargetParserPlugin(),
        ApparelParserPlugin(),
        DefaultParserPlugin(),
    ]
