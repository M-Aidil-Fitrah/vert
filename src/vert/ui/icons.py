"""Icon names for file categories."""
from vert.mime import Category

_ICONS = {
    "audio": "audio-x-generic-symbolic",
    "video": "video-x-generic-symbolic",
    "image": "image-x-generic-symbolic",
    "office": "x-office-document-symbolic",
    "pdf": "x-office-document-symbolic",
    "markdown": "text-x-generic-symbolic",
    "text": "text-x-generic-symbolic",
}


def category_icon(category: Category) -> str:
    return _ICONS[category]
