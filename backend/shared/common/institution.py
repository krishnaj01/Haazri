"""The deploying institution: name, sign-in domains, programs, terminology, roll-number format.

Read from the top-level ``institution`` section of backend/config/haazri.yaml (see
``common.config``) and available to every service as ``settings.institution``. The gateway
serves it to the web client at GET /api/v1/config.
"""

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Words the UI shows that a college may call something else (key -> default label).
DEFAULT_TERMS: dict[str, str] = {
    "professor": "Professor",
    "professors": "Professors",
    "student": "Student",
    "students": "Students",
    "roll_no": "Roll number",
    "roll_nos": "Roll numbers",
    "semester": "Semester",
    "semesters": "Semesters",
    "department": "Department",
    "departments": "Departments",
}


class ProgramDef(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str = Field(min_length=1, max_length=24, pattern=r"^[A-Z0-9_]+$")
    label: str = Field(min_length=1, max_length=64)

    @field_validator("code", mode="before")
    @classmethod
    def _upper(cls, v: object) -> object:
        return v.strip().upper() if isinstance(v, str) else v


DEFAULT_PROGRAMS = [
    ProgramDef(code="BTECH", label="B.Tech"),
    ProgramDef(code="MTECH", label="M.Tech"),
    ProgramDef(code="MSC", label="M.Sc"),
    ProgramDef(code="PHD", label="PhD"),
]


class Institution(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = "Your Institute"
    short_name: str = "Institute"
    # Google Workspace domains allowed to sign in (the `hd` claim and the email's domain must
    # both be in this list). Empty = nobody can sign in.
    email_domains: list[str] = Field(default_factory=list)
    programs: list[ProgramDef] = Field(default_factory=lambda: list(DEFAULT_PROGRAMS), min_length=1)
    # Only the keys being renamed need to be given; the rest keep their defaults.
    terms: dict[str, str] = Field(default_factory=dict)
    # Optional regular expression a roll number must match in full (e.g. "^[0-9]{8}$").
    roll_no_pattern: str | None = None

    @field_validator("email_domains", mode="before")
    @classmethod
    def _domains(cls, v: object) -> object:
        if isinstance(v, str):
            v = [p for p in v.split(",")]
        if isinstance(v, list):
            return [str(d).strip().lower().lstrip("@") for d in v if str(d).strip()]
        return v

    @field_validator("terms")
    @classmethod
    def _known_terms(cls, v: dict[str, str]) -> dict[str, str]:
        unknown = set(v) - set(DEFAULT_TERMS)
        if unknown:
            raise ValueError(f"unknown term(s): {', '.join(sorted(unknown))}")
        return {k: s.strip() for k, s in v.items() if s and s.strip()}

    @field_validator("roll_no_pattern")
    @classmethod
    def _compiles(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        try:
            re.compile(v)
        except re.error as exc:
            raise ValueError(f"roll_no_pattern is not a valid regular expression: {exc}") from exc
        return v

    @model_validator(mode="after")
    def _unique_programs(self) -> "Institution":
        codes = [p.code for p in self.programs]
        if len(codes) != len(set(codes)):
            raise ValueError("program codes must be unique")
        return self

    # ---- helpers ------------------------------------------------------------------------------
    @property
    def all_terms(self) -> dict[str, str]:
        return DEFAULT_TERMS | self.terms

    @property
    def program_codes(self) -> list[str]:
        return [p.code for p in self.programs]

    def email_allowed(self, email: str) -> bool:
        email = email.strip().lower()
        if email.count("@") != 1:
            return False
        return email.rsplit("@", 1)[1] in self.email_domains

    def roll_no_ok(self, roll_no: str) -> bool:
        if self.roll_no_pattern is None:
            return True
        return re.fullmatch(self.roll_no_pattern, roll_no) is not None
