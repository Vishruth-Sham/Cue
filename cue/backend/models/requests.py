"""Request models for Cue API endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SessionStartRequest(BaseModel):
  brief: str = ""
  setSources: str = ""
  groupFeedback: str = ""


class FeedbackRequest(BaseModel):
  sessionId: str | None = None
  type: str = "feedback"
  feedback: str = ""
  brief: str = ""
  setSources: str = ""
  groupFeedback: str = ""
  playedTrackIds: list[str] = Field(default_factory=list)
  currentTrackId: str | None = None
  pendingFeedback: list[dict[str, str]] = Field(default_factory=list)


class EmbedRequest(BaseModel):
  text: str = Field(default="", description="Text to embed with the configured embedding model.")


class LastFmEnrichRequest(BaseModel):
  artist: str = ""
  track: str = ""
  title: str = ""
  mbid: str = ""


class YouTubeSearchRequest(BaseModel):
  artist: str = ""
  title: str = ""
  query: str = ""
