from pydantic import BaseModel, SecretStr


class Config(BaseModel):
    desearch_api_key: SecretStr | None = None
