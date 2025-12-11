"""HTML parsers for HN Time Capsule."""

from parsers.frontpage import HNFrontpageParser
from parsers.article_text import ArticleTextParser

__all__ = ["HNFrontpageParser", "ArticleTextParser"]
