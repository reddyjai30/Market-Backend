from enum import Enum


class SortBy(str, Enum):
    SIMILARITY = "similarity"
    PRICE = "price"
    RATING = "rating"


class SocialSort(str, Enum):
    LATEST = "latest"
    ENGAGED = "most_engaged"
    RELEVANT = "most_relevant"
