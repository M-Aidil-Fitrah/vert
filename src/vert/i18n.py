"""gettext translations for the "vert" domain."""
import gettext as _gettext
from pathlib import Path
from typing import Optional

from vert import config

DOMAIN = "vert"
_translation: _gettext.NullTranslations = _gettext.NullTranslations()


def setup(localedir: Optional[Path] = None, languages: Optional[list[str]] = None) -> None:
    global _translation
    _translation = _gettext.translation(DOMAIN, str(localedir or config.LOCALEDIR),
                                        languages=languages, fallback=True)


def _(message: str) -> str:
    return _translation.gettext(message)


def ngettext(singular: str, plural: str, n: int) -> str:
    return _translation.ngettext(singular, plural, n)


setup()
