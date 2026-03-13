from subapi.models import Student
from tortoise import Tortoise
import asyncio


async def create_student(name: str, age: int, email: str = None) -> Student:
    try:
        stu = await Student.create(name=name, age=age, email=email)
    except Exception as e:
        print(f"Error creating student: {e}")
        return None


async def update_student(id: int, name: str, age: int = None, email: str = None) -> Student:
    try:
        stu = await Student.get(id=id)
        stu.name = name
        stu.age = age if age else age
        stu.email = email if email else None
        await stu.save()
    except Exception as e:
        print(f"Error updating student: {e}")
        return None
    return stu


async def get_students() -> list[Student]:
    try:
        students = await Student.all()
    except Exception as e:
        print(f"Error getting students: {e}")
        return []
    return students


async def init():
    await Tortoise.init(
        db_url='mysql://root:wsb5858.@127.0.0.1:3306/l_fastapi',
        modules={'models': ['subapi.model']}
    )
    await Tortoise.generate_schemas()


async def main():
    await init()
    await create_student(name="张三", age=18, email="zhangsan@example.com")
    await update_student(id=1, name="张三", age=19, email="zhangsan@example.com")
    await get_students()
    await Tortoise.close_connections()


if __name__ == '__main__':
    asyncio.run(main())
