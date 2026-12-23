import re
from uuid import UUID, uuid4
from typing import Literal, Annotated
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    HttpUrl,
    TypeAdapter,
    model_validator,
    field_validator,
)

Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1200)
]
Terms = Annotated[list[Text], Field(max_length=100)]


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, str_max_length=30000
    )

    @field_validator("*", mode="before")
    @classmethod
    def clean(cls, v):
        if isinstance(v, str) and re.search(
            r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", v
        ):
            raise ValueError("Remove control characters")
        return v


def url(v):
    if v:
        parsed = TypeAdapter(HttpUrl).validate_python(v)
        if parsed.username or parsed.password:
            raise ValueError("Use public links")
        return str(parsed)
    return ""


class Personal(Strict):
    full_name: Text
    email: Text
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    github: str = ""
    x: str = ""
    portfolio: str = ""
    _check = field_validator("linkedin", "github", "x", "portfolio")(url)


class Education(Strict):
    school: Text
    degree: Text
    location: str = ""
    date: str = ""


class Cert(Strict):
    name: Text
    date: str = ""


class Record(Strict):
    id: str = Field(default_factory=lambda: str(uuid4()))

    @field_validator("id")
    @classmethod
    def valid(cls, v):
        return str(UUID(v))


class Employment(Strict):
    company_name: str = Field(default="", max_length=160)
    role_title: str = Field(default="", max_length=160)
    start_date: str = Field(default="", max_length=60)
    end_date: str = Field(default="", max_length=60)


class Template(Record):
    employment: dict[str, Employment] = Field(default_factory=dict)
    profile_name: Text = "default"
    personal_info: Personal
    base_summary: str = Field(max_length=1000)
    base_skills: dict[Text, Terms]
    education: list[Education]
    certifications: list[Cert]
    other_sections: dict[Text, Terms] | None = None
    updated_at: str | None = None


class Project(Record):
    project_name: Text
    description: Text
    impact: Text | None = None
    tech_stack: Terms
    project_type: Literal["professional", "personal"]
    repo_url: str | None = None
    company_name: str | None = None
    role_title: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    created_at: str | None = None

    @model_validator(mode="after")
    def links(self):
        if self.repo_url and self.project_type != "personal":
            raise ValueError("Only personal projects can have links")
        self.repo_url = url(self.repo_url) or None
        return self


class Start(Strict):
    raw_jd_text: str = Field(min_length=10, max_length=30000)
    optional_skills_input: str = Field(default="", max_length=2000)
    optional_projects_input: str = Field(default="", max_length=3000)
    profile_id: str


class JD(Strict):
    role_title: str
    seniority_level: str
    location_constraint: str
    must_have_skills: Terms
    nice_to_have_skills: Terms
    ats_keywords: Terms


class Transfer(Strict):
    jd_requirement: Text
    resume_evidence: Text


class Match(Strict):
    match_score_estimate: int = Field(ge=0, le=100)
    exact_matches: Terms
    partial_or_transferable: list[Transfer]
    missing_gaps: Terms


class Directive(Strict):
    section: str
    action: str
    instruction: str


class Questions(Strict):
    requires_human_input: bool
    questions: Terms


class UQ(Strict):
    jd_analysis: JD
    resume_match_analysis: Match
    tailoring_directives: list[Directive]
    hitl_checkpoint: Questions


class Approval(Strict):
    must_have_skills: Terms
    nice_to_have_skills: Terms
    ats_keywords: Terms
    confirmed: Terms
    answers: list[str]


class Score(Strict):
    id: str
    relevance_score: int = Field(ge=0, le=100)
    selection_reason: Text


class Ranking(Strict):
    projects: list[Score]


class Selection(Strict):
    action: Literal["replace", "repick", "reset", "draft"]
    keep: list[str] = Field(max_length=5)
    excluded: list[str]
    steering: str = Field(max_length=1500)
    manual: list[Project] = Field(max_length=20)


class Copy(Strict):
    id: str
    bullets: list[Text] = Field(min_length=2, max_length=3)


class Writing(Strict):
    summary: Text
    entries: list[Copy]


class Entry(Strict):
    id: str
    title: Text
    bullets: list[Text] = Field(min_length=1, max_length=10)


class Draft(Strict):
    summary: str = Field(max_length=2000)
    skills: dict[Text, Terms]
    entries: list[Entry] = Field(max_length=5)


class Edit(Strict):
    draft: Draft
    action: Literal["save", "fit", "pdf", "docx", "ask"] = "save"
    request: str = Field(default="", max_length=1000)


class Patch(Strict):
    op: Literal["replace"]
    path: str
    value: Text


class Suggestions(Strict):
    patches: list[Patch] = Field(max_length=12)
    message: str
