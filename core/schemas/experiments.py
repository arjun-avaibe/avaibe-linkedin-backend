"""Tests on suggestions and ideas (core/api/views/experiments.py)."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from core.schemas.fields import SuggestionKey, TestMetric, TestWeeks, one_line


class ExperimentIn(BaseModel):
    """"Try it": start a test of one suggestion or idea."""

    model_config = ConfigDict(extra="forbid")
    account_id: int
    key: SuggestionKey
    title: Annotated[str, Field(min_length=1, max_length=300), AfterValidator(one_line)]
    metric: TestMetric
    weeks: TestWeeks


class ExperimentPostsIn(BaseModel):
    """The posts that belong to a test (replaces the current list)."""

    model_config = ConfigDict(extra="forbid")
    post_ids: list[int] = Field(max_length=200)
