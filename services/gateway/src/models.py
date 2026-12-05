"""Gateway domain models shared by routes and services."""
from pydantic import BaseModel, Field, field_validator


class Profile(BaseModel):
    skills: list[str] = Field(default_factory=list, max_length=30)
    hours_per_week: float = Field(gt=0, le=168)
    weeks_available: int = Field(ge=1, le=52)
    team_size: int = Field(ge=1, le=10)
    compute: str = Field(pattern=r"^(laptop|free_gpu|paid)$")
    goal: str = Field(pattern=r"^(startup|portfolio|course_project)$")
    interests: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("skills", "interests")
    @classmethod
    def bound_profile_terms(cls, values):
        if any(len(value) > 80 for value in values):
            raise ValueError("Profile terms must be 80 characters or fewer")
        return [value.strip() for value in values if value.strip()]

    @property
    def available_hours(self):
        return self.hours_per_week * self.weeks_available * self.team_size
