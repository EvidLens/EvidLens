# app/modules/core_os/models.py
# Funding Radar + Report Templates — owned by core_os only
# No other module touches these tables

from typing import Optional
from sqlmodel import SQLModel, Field

class Funder(SQLModel, table=True):
    __tablename__ = "funders"
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, description="Unique funder name, e.g. Equity Bank - SME Loan")
    type: str = Field(default="Bank", index=True, description="Bank, SACCO, MFI, Venture Capital, Angel Network, Development Finance, Grant, Grant / Government, Government Loan")
    sector: str = Field(default="All Sectors")
    county: str = Field(default="All Counties")
    min_amount: float = Field(default=0)
    max_amount: float = Field(default=0)
    rate_display: str = Field(default="", description="Human readable, e.g. 13-16% p.a. indicative")
    rate_min: Optional[float] = Field(default=None, description="None = Equity / Grant / Unverified, no interest")
    rate_max: Optional[float] = Field(default=None)
    rate_type: str = Field(default="indicative_range", description="indicative_range, equity, grant, government_fee, unverified")
    rating: float = Field(default=4.0)
    requirements: str = Field(default="")
    apply_link: str = Field(default="")
    source_url: str = Field(default="")
    verification_status: str = Field(default="indicative")
    disclaimer: str = Field(default="")

class ReportTemplate(SQLModel, table=True):
    __tablename__ = "report_templates"
    __table_args__ = {"extend_existing": True}

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    report_type: str = Field(index=True, description="EXEC_BRIEF, MARKET_FEASIBILITY, INDUSTRY_OUTLOOK, etc. Unique")
    series: str = Field(default="")
    pages: str = Field(default="")
    audience: str = Field(default="")
    is_premium: bool = Field(default=False)
    description: str = Field(default="")
    sections: str = Field(default="[]", description="JSON string of [{key, title}]")
