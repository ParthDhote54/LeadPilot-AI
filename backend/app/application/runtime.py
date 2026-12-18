import os

from backend.app.application.outbox import Outbox
from backend.app.application.workflow import LeadWorkflow
from backend.app.core.config import Clock
from backend.app.core.faults import Faults
from backend.app.core.telemetry import WorkflowTrace
from backend.app.infrastructure.db import make_engine, sessions
from backend.app.integrations.qualification import GeminiProvider, OfflineProvider
from backend.app.integrations.simulation import SimulatedBooking, SimulatedDelivery


class Runtime:
    def __init__(self, config, *, clock=None, model=None, delivery=None, booking=None):
        self.config = config
        self.clock = clock or Clock()
        self.faults = Faults(config.fault_injection and config.environment != "production")
        self.engine = make_engine(config.database_url)
        self.sessions = sessions(self.engine)
        key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not key:
            from dotenv import dotenv_values
            env_file = dotenv_values(".env")
            key = env_file.get("GEMINI_API_KEY") or env_file.get("GOOGLE_API_KEY")
        if model is None:
            if config.environment == "production" and not config.public_demo and (config.model_mode == "offline" or not key):
                raise ValueError("Production requires a configured Gemini provider")
            if config.model_mode == "gemini" and not key:
                raise ValueError("Gemini mode requires GEMINI_API_KEY")
            model = (GeminiProvider(config.gemini_model, config.prompt_version, config.model_timeout, api_key=key)
                     if key and config.model_mode != "offline" else OfflineProvider())
        self.model_name = getattr(model, "model", "offline-rules")
        self.workflow = LeadWorkflow(self.sessions, config, self.clock, model, self.faults, booking or SimulatedBooking(),
                                     trace=WorkflowTrace(config.trace_enabled))
        self.outbox = Outbox(self.sessions, config, self.clock, delivery or SimulatedDelivery(self.faults))

    def tick(self):
        # Run delivery first so an opt-out received during model evaluation can cancel pending actions.
        sent = self.outbox.tick()
        expired = self.workflow.expire_one()
        processed = self.workflow.process_one()
        return sent or expired or processed
