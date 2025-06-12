from typing import List

from pydantic import BaseModel


class FileProcessRequest(BaseModel):
    file_ids: List[int]