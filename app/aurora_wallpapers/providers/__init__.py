"""Photo sources. Each module exposes NAME, LABEL, TOPICS and blocking network calls meant for net.run()."""
from . import nasa, wikimedia

PROVIDERS = {wikimedia.NAME: wikimedia, nasa.NAME: nasa}


def label(name):
    mod = PROVIDERS.get(name)
    return mod.LABEL if mod else name
