"""Photo sources. Each module exposes NAME, LABEL, TOPICS and blocking network calls meant for net.run()."""
from . import bing, nasa, wikimedia

# the ordered sources of the "providers" key; Bing is separate: off by default, its own key
PROVIDERS = {wikimedia.NAME: wikimedia, nasa.NAME: nasa}
OPTIONAL = {bing.NAME: bing}


def active_order(settings):
    """Source names to use, in order: the "providers" key, then Bing when it is turned on."""
    order = [p for p in settings.get_strv("providers") if p in PROVIDERS]
    if settings.get_boolean("provider-bing-enabled"):
        order.append(bing.NAME)
    return order


def label(name):
    mod = PROVIDERS.get(name) or OPTIONAL.get(name)
    return mod.LABEL if mod else name
