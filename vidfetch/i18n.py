import locale
import re

from vidfetch.strings import STRINGS

SUPPORTED_LANGUAGES = ["en", "ar", "fr"]


def detect_system_language() -> str:
    try:
        full, _ = locale.getdefaultlocale()
        if full:
            code = full.split("_")[0].lower()
            if code in SUPPORTED_LANGUAGES:
                return code
            if code == "ar":
                return "ar"
    except Exception:
        pass
    return "en"


class I18nManager:
    def __init__(self, lang: str = "en"):
        self.lang = lang if lang in SUPPORTED_LANGUAGES else "en"
        self._callbacks = []

    def _(self, key: str, **kwargs) -> str:
        text = STRINGS.get(self.lang, {}).get(key)
        if text is None:
            text = STRINGS["en"].get(key, key)
        if kwargs:
            try:
                text = text.format(**kwargs)
            except KeyError:
                pass
        return text

    def set_language(self, lang: str):
        if lang in SUPPORTED_LANGUAGES and lang != self.lang:
            self.lang = lang
            for cb in self._callbacks:
                try:
                    cb(self.lang)
                except Exception:
                    pass

    def on_change(self, callback):
        self._callbacks.append(callback)
        return callback


_global_i18n = None


def get_i18n(lang: str = "en") -> I18nManager:
    global _global_i18n
    if _global_i18n is None:
        _global_i18n = I18nManager(lang)
    return _global_i18n
