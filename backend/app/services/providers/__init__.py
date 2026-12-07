"""The AI providers behind one door: which company runs a model is a setting, not code.

How it fits together
- The app asks for a model by its usual name (the fal id it has always used, e.g.
  "fal-ai/bytedance/omnihuman/v1.5"), with fal-shaped inputs, and reads a fal-shaped result.
- ROUTES (config.AI_ROUTES) says, for a model, which providers to try in order:
  ["byteplus:realman_avatar_picture_omni15_cv", "fal:fal-ai/bytedance/omnihuman/v1.5"].
  A model with no route goes to fal, as before.
- Each provider is one module in this package (app/services/providers/) with a class decorated by @register. It translates the
  fal-shaped inputs into its own request and its answer back into the fal shape, and says its price.

Adding a provider = adding one file here (and a route in .env). Nothing else changes.
"""
from __future__ import annotations

import importlib
import pkgutil
from dataclasses import dataclass

from ...infrastructure import config


class Provider:
    """What every provider offers. Status is "running", "done" or "failed".

    submit, status and result are async: they run on the job loop (services/background.py), which waits for
    many tasks at once. How many run at once at a provider is `background.limit(name)`."""
    name = ""
    label = ""                        # how the service is named in logs and alerts

    def available(self) -> bool:      # keys present (an unavailable provider is skipped)
        return False

    async def submit(self, model: str, args: dict) -> str:
        raise NotImplementedError

    async def status(self, model: str, task: str) -> str:
        raise NotImplementedError

    async def result(self, model: str, task: str) -> dict:
        raise NotImplementedError

    def price(self, model: str) -> tuple[float, str] | None:
        """(USD per unit, "image" | "second" | "request"), or None when unknown."""
        return None


REGISTRY: dict[str, Provider] = {}


def register(cls):
    REGISTRY[cls.name] = cls()
    return cls


@dataclass(frozen=True)
class Route:
    provider: Provider
    model: str                         # the model's name at that provider


_loaded = False


def _load() -> None:
    """Imports every provider module once (one imported on its own does not count as all of them)."""
    global _loaded
    if _loaded:
        return
    for m in pkgutil.iter_modules(__path__):
        importlib.import_module(f"{__name__}.{m.name}")
    _loaded = True


def routes(model: str) -> list[Route]:
    """The providers to try for a model, in order, keeping only those that can run now."""
    _load()
    out = []
    for step in config.AI_ROUTES.get(model) or [f"fal:{model}"]:
        name, _, pmodel = step.partition(":")
        p = REGISTRY.get(name)
        if p and p.available():
            out.append(Route(p, pmodel or model))
    return out


def get(name: str) -> Provider | None:
    _load()
    return REGISTRY.get(name)


# A task id carries its provider ("byteplus:7a1c…"), so a result can be collected and billed later,
# after a restart too. fal's ids stay bare, as they always were.
def task_id(provider: str, task: str) -> str:
    return task if provider == "fal" else f"{provider}:{task}"


def split_task(rid: str | None) -> tuple[str, str]:
    _load()
    if rid and ":" in rid:
        name, _, task = rid.partition(":")
        if name in REGISTRY:
            return name, task
    return "fal", rid or ""
