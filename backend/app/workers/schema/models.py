from pydantic import BaseModel, Field


class Column(BaseModel):
    name: str
    type: str


class ForeignKey(BaseModel):
    columns: list[str]
    target: str
    target_columns: list[str]


class Table(BaseModel):
    schema_name: str
    name: str
    columns: list[Column]
    primary_key: list[str] = Field(default_factory=list)
    foreign_keys: list[ForeignKey] = Field(default_factory=list)

    @property
    def qualified(self) -> str:
        return f"{self.schema_name}.{self.name}"


class Catalog(BaseModel):
    """Approved metadata only. Contains no business rows."""
    tables: list[Table] = Field(default_factory=list)
