"""The publishing queue (apps/content/views/planner.py, and the rows of the Excel plan import)."""

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from common.fields import URL_PATTERN, CarouselTheme, Goal, OptionalLocalDateTime, PlannedFormat, PollDuration, optional_text


class CarouselSlide(BaseModel):
    model_config = ConfigDict(extra="forbid")
    headline: str = Field(default="", max_length=120)
    body: str = Field(default="", max_length=400)


class PlannedDetails(BaseModel):
    """Format-specific fields. Only the ones that belong to the post's format are kept."""

    model_config = ConfigDict(extra="forbid")

    # carousel
    document_title: str | None = Field(default=None, max_length=100)
    # carousel built in the app: the slides and their look (the PDF itself is made in the browser and uploaded as media)
    slides: list[CarouselSlide] | None = Field(default=None, max_length=20)
    carousel_theme: CarouselTheme | None = None
    carousel_accent: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    # video
    subtitles: bool | None = None
    # article / newsletter
    title: str | None = Field(default=None, max_length=150)
    link: str | None = Field(default=None, max_length=500, pattern=URL_PATTERN)
    # poll (LinkedIn: question up to 140 characters, 2-4 options of up to 30 characters)
    question: str | None = Field(default=None, max_length=140)
    options: list[str] | None = None
    duration: PollDuration | None = None

    @field_validator("options")
    @classmethod
    def _options(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        v = [o.strip() for o in v if o.strip()]
        if not 2 <= len(v) <= 4:
            raise ValueError("A poll needs 2 to 4 options")
        if any(len(o) > 30 for o in v):
            raise ValueError("Each poll option can be at most 30 characters")
        return v


FORMAT_DETAIL_FIELDS = {
    "text": set(),
    "image": set(),
    "carousel": {"document_title", "slides", "carousel_theme", "carousel_accent"},
    "video": {"subtitles"},
    "article": {"title", "link"},
    "poll": {"question", "options", "duration"},
}


class PlannedPostIn(BaseModel):
    account_id: int
    format: PlannedFormat = "text"
    details: PlannedDetails = Field(default_factory=PlannedDetails)
    caption: str = Field(min_length=1, max_length=3000)  # LinkedIn's post text limit
    image_alt: optional_text(300) = None
    scheduled_at: OptionalLocalDateTime = None  # None = no date planned yet
    # Required: what the post aims for (Brand awareness, Leads, Sales or Engagement)
    goal: Goal
    topic: optional_text(200) = None
    industry: optional_text(200) = None
    cta: optional_text(300) = None
    keywords: list[str] = []

    @model_validator(mode="after")
    def _details_for_format(self) -> "PlannedPostIn":
        if self.format == "poll" and (not self.details.question or not self.details.options):
            raise ValueError("A poll needs a question and 2 to 4 options")
        return self

    def stored_details(self) -> dict:
        """Only the fields that belong to this format, without empty values."""
        keep = FORMAT_DETAIL_FIELDS[self.format]
        return {k: v for k, v in self.details.model_dump().items() if k in keep and v not in (None, "", [])}


class MarkPostedIn(BaseModel):
    post_url: str = Field(min_length=10, max_length=500)
