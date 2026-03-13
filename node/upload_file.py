from typing import Annotated
from fastapi import UploadFile, File, Form, APIRouter

router = APIRouter()


@router.post("/uploadfiles/")
async def create_upload_files(
        files: Annotated[
            list[UploadFile], File(description="Multiple files as UploadFile")
        ],
):
    return {"filenames": [file.filename for file in files]}


@router.post("/files/")
async def create_file(
        file: Annotated[bytes, File()],
        fileb: Annotated[list[UploadFile], File()],
        token: Annotated[str, Form()],
):
    return {
        "file_size": len(file),
        "token": token,
        "fileb_content_type": [{file.filename: file.content_type} for file in fileb],
    }
