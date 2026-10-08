import re
from typing import Annotated

from pydantic import AfterValidator, Field

CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9\-_ ]*$")


def _code(v: str) -> str:
    v = " ".join(v.split()).upper()
    if not CODE_RE.match(v):
        raise ValueError("use letters, digits, '-', '_' or spaces")
    return v


def _text(v: str) -> str:
    v = " ".join(v.split())
    if not v:
        raise ValueError("must not be blank")
    return v


Code = Annotated[str, Field(min_length=2, max_length=32), AfterValidator(_code)]
ShortCode = Annotated[str, Field(min_length=2, max_length=16), AfterValidator(_code)]
Text = Annotated[str, Field(min_length=1, max_length=200), AfterValidator(_text)]
