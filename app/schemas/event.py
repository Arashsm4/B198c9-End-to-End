from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, model_validator
from app.catalog import CHANNELS, CYCLES

# A number with the wrong identity is not evidence; it is a very confident mistake.
class Measurement(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False, extra="forbid", frozen=True)
    event_id: str
    sensor: str
    cycle: int = Field(ge=1, le=CYCLES)
    sample: int = Field(ge=0)
    offset_ms: int = Field(ge=0, lt=60000)
    unit: str
    quantity: str
    value: float
    # Does this tag, unit and time grid agree? The measurement has to pass customs.
    @model_validator(mode="after")
    def consistent(self, info: ValidationInfo):
        catalog = CHANNELS if info.context is None else info.context
        if self.sensor not in catalog:
            raise ValueError("unknown sensor")
        quantity, unit, hz = catalog[self.sensor]
        if (self.quantity, self.unit) != (quantity, unit):
            raise ValueError("quantity or unit mismatch")
        if self.offset_ms * hz != self.sample * 1000:
            raise ValueError("sample outside time grid")
        if self.event_id != f"{self.cycle}:{self.sensor}:{self.sample}":
            raise ValueError("noncanonical event ID")
        return self

    def row(self):
        # Stable storage order. Moving columns for aesthetics would make SQL very unhappy.
        return (self.event_id, self.sensor, self.cycle, self.sample, self.offset_ms,
                self.unit, self.quantity, self.value)
