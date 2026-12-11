"""Data-only diagram schema shared by lesson generation and offline export."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


X = Annotated[float, Field(ge=0, le=480)]
Y = Annotated[float, Field(ge=0, le=240)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class Shape(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    color: Literal["blue", "amber", "pink", "muted", "ink"]


class Rect(Shape):
    type: Literal["rect"]
    x: X
    y: Y
    width: Annotated[float, Field(gt=0, le=480)]
    height: Annotated[float, Field(gt=0, le=240)]

    @model_validator(mode="after")
    def fits_canvas(self):
        if self.x + self.width > 480 or self.y + self.height > 240:
            raise ValueError("图形超出画布")
        return self


class Line(Shape):
    type: Literal["line"]
    x1: X
    y1: Y
    x2: X
    y2: Y
    dashed: bool = False


class Circle(Shape):
    type: Literal["circle"]
    cx: X
    cy: Y
    r: Annotated[float, Field(gt=0, le=120)]

    @model_validator(mode="after")
    def fits_canvas(self):
        if self.r > min(self.cx, 480 - self.cx, self.cy, 240 - self.cy):
            raise ValueError("图形超出画布")
        return self


class Text(Shape):
    type: Literal["text"]
    x: X
    y: Y
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=48)]


class Frame(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    caption: Label
    shapes: Annotated[list[Annotated[Rect | Line | Circle | Text, Field(discriminator="type")]],
                      Field(min_length=1, max_length=24)]

    @model_validator(mode="after")
    def has_diagram(self):
        if all(isinstance(shape, Text) for shape in self.shapes):
            raise ValueError("图解不能只有文字")
        return self


class Animation(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    kind: Literal["animation"]
    frames: Annotated[list[Frame], Field(min_length=2, max_length=8)]

    @model_validator(mode="after")
    def changes_between_steps(self):
        if any(a.shapes == b.shapes for a, b in zip(self.frames, self.frames[1:])):
            raise ValueError("相邻步骤的图形必须有变化")
        return self
