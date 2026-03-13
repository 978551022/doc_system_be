from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

router = APIRouter(prefix="/api/v1", tags=["yield"])


class InternalError(Exception):
    pass


def get_username():
    try:
        yield "Rick"
    except InternalError:
        print("Oops, we didn't raise again, Britney 😱")


@router.get("/items19/{item_id}")
def get_item(item_id: str, username: Annotated[str, Depends(get_username)]):
    if item_id == "portal-gun":
        raise InternalError(
            f"The portal gun is too dangerous to be owned by {username}"
        )
    if item_id != "plumbus":
        raise HTTPException(
            status_code=404, detail="Item not found, there's only a plumbus here"
        )
    return item_id


def dependency_with_yield():
    print("1. 设置阶段 - 在 yield 之前执行")
    resource = "某个资源"

    try:
        print("2. 暂停并返回资源给使用者")
        yield resource  # ⭐ 关键：在这里暂停！
        print("4. 恢复执行 - 路由函数已完成")

    except Exception as e:
        print(f"5. 如果路由函数抛出异常: {e}")
        raise
    finally:
        print("6. 清理阶段 - 无论如何都会执行")  # ⭐ 保证清理


@router.get("/example")
def example(dep=Depends(dependency_with_yield)):
    print("3. 路由函数正在使用资源")
    print(dep)
    # 如果这里抛出异常，仍然会执行 finally 块
    return {"status": "ok"}
