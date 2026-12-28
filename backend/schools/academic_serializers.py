from rest_framework import serializers
from .academic_models import (
    AcademicYear, Term, Curriculum, EducationLevel, Grade, Subject, Topic,
    LearningObjective, ClassGroup, Enrollment, TeacherAllocation, ParentStudentLink,
)


class SchoolScopedSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicYear
        fields = "__all__"
        read_only_fields = ("id", "school", "created_at", "updated_at")

    def validate(self, attrs):
        attrs = super().validate(attrs)
        school_id = self.context["request"].user.school_id
        for field, value in attrs.items():
            if hasattr(value, "school_id") and value.school_id != school_id:
                raise serializers.ValidationError({field: "This record belongs to another school."})
            if field in {"teacher", "student", "parent", "class_teacher"} and value.school_id != school_id:
                raise serializers.ValidationError({field: "This account belongs to another school."})
        return attrs


def scoped_serializer(model, name):
    meta = type("Meta", (), {"model": model, "fields": "__all__", "read_only_fields": ("id", "school", "created_at", "updated_at")})
    return type(name, (SchoolScopedSerializer,), {"Meta": meta})


AcademicYearSerializer = scoped_serializer(AcademicYear, "AcademicYearSerializer")
TermSerializer = scoped_serializer(Term, "TermSerializer")
CurriculumSerializer = scoped_serializer(Curriculum, "CurriculumSerializer")
EducationLevelSerializer = scoped_serializer(EducationLevel, "EducationLevelSerializer")
GradeSerializer = scoped_serializer(Grade, "GradeSerializer")
SubjectSerializer = scoped_serializer(Subject, "SubjectSerializer")
TopicSerializer = scoped_serializer(Topic, "TopicSerializer")
LearningObjectiveSerializer = scoped_serializer(LearningObjective, "LearningObjectiveSerializer")
ClassGroupSerializer = scoped_serializer(ClassGroup, "ClassGroupSerializer")
EnrollmentSerializer = scoped_serializer(Enrollment, "EnrollmentSerializer")
TeacherAllocationSerializer = scoped_serializer(TeacherAllocation, "TeacherAllocationSerializer")
ParentStudentLinkSerializer = scoped_serializer(ParentStudentLink, "ParentStudentLinkSerializer")
