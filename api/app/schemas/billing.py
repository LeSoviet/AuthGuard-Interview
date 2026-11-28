"""Checkout and billing portal contracts."""

from __future__ import annotations

from pydantic import BaseModel


class CheckoutResponse(BaseModel):
    url: str


class PortalResponse(BaseModel):
    url: str
