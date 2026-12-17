from datetime import date as Date
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, model_validator

Time = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Required = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
SceneNo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10)]


class Scene(BaseModel):
    number: SceneNo
    description: Short = ""
    time: Time


class Cast(BaseModel):
    name: Required
    character: Short = ""
    call_time: Time


class Sheet(BaseModel):
    title: Short = "Untitled shoot"
    date: Date
    location: Short = ""
    general_call: Time
    notes: Annotated[str, StringConstraints(max_length=2000)] = ""
    scenes: list[Scene] = Field(default_factory=list, max_length=200)
    cast: list[Cast] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def _sort(self):
        self.scenes.sort(key=lambda s: (s.time, s.number))
        self.cast.sort(key=lambda c: (c.call_time, c.name.lower()))
        return self


class ParseIn(BaseModel):
    text: Annotated[str, StringConstraints(max_length=20000)]
    default_time: Time = "07:00"
