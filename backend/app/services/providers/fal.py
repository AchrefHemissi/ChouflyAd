"""fal.ai: every model the app uses, under its fal id (the inputs and results are already fal-shaped)."""
from ...infrastructure import config
from . import Provider, register


@register
class Fal(Provider):
    name = "fal"
    label = "fal"

    def available(self) -> bool:
        return bool(config.FAL_KEY)

    async def submit(self, model: str, args: dict) -> str:
        import fal_client
        return (await fal_client.submit_async(model, arguments=args)).request_id

    async def status(self, model: str, task: str) -> str:
        import fal_client
        return "done" if isinstance(await fal_client.status_async(model, task), fal_client.Completed) else "running"

    async def result(self, model: str, task: str) -> dict:
        import fal_client
        return await fal_client.result_async(model, task)

    def price(self, model: str):
        from .. import costs        # fal's live price API, with the fallbacks from config
        usd, unit, _ = costs.fal_price(model)
        return usd, unit
