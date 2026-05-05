from pydantic import BaseModel, ConfigDict, Field


class Task2QuestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question_text: str = Field(validation_alias="question")
    task_type: str = "task2"
    task1_image_url: str | None = None
    task1_visual_type: str | None = None
