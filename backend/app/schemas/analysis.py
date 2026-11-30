from pydantic import BaseModel, Field, HttpUrl, model_validator

class ArticleAnalysisRequest(BaseModel):
    text: str | None = Field(default=None, max_length=50000)
    url: HttpUrl | None = None
    article_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def one_input(self):
        if sum(value is not None and value != "" for value in (self.text, self.url, self.article_id)) != 1:
            raise ValueError("Provide exactly one of text, url, or article_id.")
        if self.text is not None and len(self.text.strip()) < 20:
            raise ValueError("Article text must contain at least 20 characters.")
        return self
