"""Contracts for synthetic sample letters and CSVs."""

from __future__ import annotations

from pydantic import BaseModel


class SampleLetter(BaseModel):
    id: str
    title: str
    text: str


class SampleCsv(BaseModel):
    id: str
    title: str
    content: str


class SamplesResponse(BaseModel):
    letters: list[SampleLetter]
    csvs: list[SampleCsv]
