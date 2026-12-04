"""Persistence functions for voice agents."""

from sqlalchemy.orm import Session

from app.models.agent import Agent


def create_agent(session: Session, agent: Agent) -> Agent:
    """Add an agent to the current transaction and assign database defaults."""
    session.add(agent)
    session.flush()
    return agent
