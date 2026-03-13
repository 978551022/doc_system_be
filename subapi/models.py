from tortoise.fields import (CharField, IntField, OneToOneField, CASCADE,
                             ManyToManyField, FloatField, ForeignKeyField)
from tortoise.models import Model
from tortoise.contrib.pydantic import pydantic_model_creator
# 确保与Pydantic 2.x兼容
from pydantic import model_validator

from tortoise.fields import DatetimeField


class StudentProfile(Model):
    id = IntField(pk=True)
    student_id = IntField()
    bio = CharField(max_length=255, null=True)
    address = CharField(max_length=100, null=True)
    phone_number = CharField(max_length=11, null=True)
    graduation_year = IntField(null=True)

    class Meta:
        table = "student_profiles"
        app_label = "subapi"
        db_table = "student_profiles"
        default_connection = "default"


class Student(Model):
    id = IntField(pk=True)
    name = CharField(max_length=50)
    age = IntField()
    email = CharField(max_length=100, null=True)
    created_at = DatetimeField(auto_now_add=True)
    updated_at = DatetimeField(auto_now=True)
    profile = OneToOneField("subapi.StudentProfile", related_name="student", on_delete=CASCADE, null=True, source_field="profile_id")

    class Meta:
        table = "students"
        app_label = "subapi"
        db_table = "students"
        default_connection = "default"


class Grade(Model):
    id = IntField(pk=True)
    score = FloatField()
    student = ForeignKeyField("subapi.Student", related_name="grades", on_delete=CASCADE)
    courses = ForeignKeyField("subapi.Course", related_name="students")


class Course(Model):
    id = IntField(pk=True)
    name = CharField(max_length=50)
    # students = ManyToManyField("subapi.Student",
    #                            related_name="courses",
    #                            through="student_course")


class StudentCourse(Model):
    id = IntField(pk=True)
    student = ForeignKeyField("subapi.Student", related_name="student_course")
    course = ForeignKeyField("subapi.Course", related_name="student_course")
    score = FloatField()

    class Meta:
        table = "student_course"
        unique_together = ("student", "course")
        app_label = "subapi"
        db_table = "student_course"
        default_connection = "default"


# 创建Pydantic模型
StudentProfile_Pydantic = pydantic_model_creator(StudentProfile, name="StudentProfileOut", exclude=("student",))
Student_Pydantic = pydantic_model_creator(Student, name="StudentOut", exclude=("profile",))
StudentCreate_Pydantic = pydantic_model_creator(Student, name="StudentCreate", include=("name", "age", "email"))
