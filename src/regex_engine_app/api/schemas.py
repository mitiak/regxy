from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class SourceType(StrEnum):
    WEBSITE = "website"
    SOURCE_CODE = "source_code"
    NOTEBOOK = "notebook"


class LocatorType(StrEnum):
    HTTP = "http"
    FILESYSTEM = "filesystem"


class ScanRequest(BaseModel):
    source_type: SourceType
    locator_type: LocatorType
    location: str = Field(min_length=1)
    patterns: list[str] = Field(min_length=1)
    headers: dict[str, str] | None = None
    encoding: str | None = "utf-8"


class ScanResponse(BaseModel):
    scan_id: int
    source_type: SourceType
    locator_type: LocatorType
    location: str
    matches: list[str]
    status: str
    created_at: datetime


class AsyncScanResponse(BaseModel):
    scan_id: int
    source_type: SourceType
    locator_type: LocatorType
    location: str
    status: str
    created_at: datetime


class MatchDetail(BaseModel):
    pattern: str
    matched_text: str


class ScanDetailResponse(BaseModel):
    scan_id: int
    source_type: SourceType
    locator_type: LocatorType
    location: str
    status: str
    created_at: datetime
    matches: list[MatchDetail]


class ScanListResponse(BaseModel):
    items: list[ScanDetailResponse]
    total: int
    limit: int
    offset: int
