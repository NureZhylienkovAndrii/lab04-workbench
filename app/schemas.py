from typing import Literal

from pydantic import BaseModel, Field


class TestCase(BaseModel):
    id: str = Field(description="Unique test case identifier")
    title: str = Field(description="Test case title")
    preconditions: str = Field(description="Required initial conditions")
    input_data: str = Field(description="Input data for the test")
    steps: list[str] = Field(description="Test execution steps")
    expected_result: str = Field(description="Expected observable result")
    priority: Literal["high", "medium", "low"] = Field(description="Test case priority")


class TestSuite(BaseModel):
    test_cases: list[TestCase] = Field(description="A set of 3 to 8 test cases")
    assumptions: list[str] = Field(
        description="Assumptions and unconfirmed requirements"
    )


class Review(BaseModel):
    approved: bool = Field(description="Whether the test suite passes the review")
    issues: list[str] = Field(
        description="Up to 5 specific issues requiring correction"
    )
    summary: str = Field(description="Brief review conclusion")
