from typing import Literal
from pydantic import BaseModel


class PollOut(BaseModel):
    id: int
    category: str
    question: str
    option_a: str
    option_b: str
    votes_a: int
    votes_b: int
    total_votes: int
    user_choice: Literal["A", "B"] | None = None


class PollVoteRequest(BaseModel):
    choice: Literal["A", "B"]


class StatsOut(BaseModel):
    active_users: int
    in_chat_users: int
    waiting_users: int
