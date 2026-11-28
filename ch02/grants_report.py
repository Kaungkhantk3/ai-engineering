"""Grants report: validate the InnoNet grants CSV export and summarise it.

Run from the project root:
    uv run python ch02/grants_report.py
"""
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

CSV_PATH = Path(__file__).parent / "data" / "grants.csv"
WINDOW_DAYS = 60

Category = Literal[
    "Student Scholarships & Grants",
    "University & Institutional Funding",
    "NGO & Community Grants",
    "Startup & Innovation Funding",
    "Healthcare & Public Health Grants",
    "National & Government-Level Funding",
    "Research Grants & Fellowships",
]
Status = Literal["Open", "Rolling", "Upcoming"]


class Grant(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    category: Category = Field(alias="Category")
    title: str = Field(alias="Opportunity Title", min_length=1)
    funder: str = Field(alias="Funder", min_length=1)
    applicant_type: str = Field(alias="Applicant Type")
    eligible_countries: str = Field(alias="Eligible Countries")
    grant_amount: str = Field(alias="Grant Amount")
    deadline_text: str = Field(alias="Application Deadline & Timezone")
    funding_type: str = Field(alias="Funding Type")
    application_link: str = Field(alias="Application Link")
    status: Status = Field(alias="Status")
    last_checked: date = Field(alias="Date Last Checked")
    notes: str = Field(alias="Notes")
    approved: Literal["Yes", "No"] = Field(alias="Approved for Website")
    deadline: date | None = Field(default=None, alias="Deadline Date")

    @field_validator("deadline", mode="before")
    @classmethod
    def empty_to_none(cls, v):
        return None if v == "" else v


def load_and_validate(path: Path):
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    valid, errors = [], []
    for sheet_row, row in enumerate(df.to_dict(orient="records"), start=2):
        try:
            valid.append(Grant.model_validate(row))
        except ValidationError as e:
            errors.append((sheet_row, e))
    return valid, errors


def main() -> None:
    valid, errors = load_and_validate(CSV_PATH)
    today = date.today()
    cutoff = today + timedelta(days=WINDOW_DAYS)

    # 1. Validation
    print(f"Loaded {len(valid) + len(errors)} rows: {len(valid)} valid, {len(errors)} invalid")
    for sheet_row, e in errors:
        print(f"  Sheet row {sheet_row}:")
        for err in e.errors():
            print(f"    {err['loc'][0]}: {err['msg']} | got: {repr(err['input'])[:60]}")

    # 2. Closing soon
    soon = sorted(
        (g for g in valid if g.deadline is not None and today <= g.deadline <= cutoff),
        key=lambda g: g.deadline,
    )
    print(f"\nClosing in the next {WINDOW_DAYS} days ({len(soon)}):")
    for g in soon:
        print(f"  {g.deadline}  ({(g.deadline - today).days:>3} days)  {g.title}")

    # 3. Data-quality warning: Open grants with no Deadline Date
    open_no_date = [g for g in valid if g.status == "Open" and g.deadline is None]
    if open_no_date:
        print(f"\nWARNING: {len(open_no_date)} Open grant(s) have no Deadline Date "
              "(the list above may be incomplete):")
        for g in open_no_date:
            print(f"  {g.title}\n    text: {g.deadline_text}")

    # 4. Counts
    print("\nGrants per category:")
    print(pd.Series([g.category for g in valid]).value_counts().to_string())
    print("\nGrants per funder (top 10):")
    print(pd.Series([g.funder for g in valid]).value_counts().head(10).to_string())


if __name__ == "__main__":
    main()