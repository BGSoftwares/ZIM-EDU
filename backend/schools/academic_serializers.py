from rest_framework import serializers
from .academic_models import (
    AcademicYear, Term, Curriculum, EducationLevel, Grade, Subject, Topic,
    LearningObjective, ClassGroup, Enrollment, TeacherAllocation, ParentStudentLink,
)


def _related_records(record, seen=None):
    """Yield a model record and its forward-FK dependencies."""
    if record is None or not hasattr(record, "_meta"):
        return
    seen = seen or set()
    identity = (record.__class__, getattr(record, "pk", None) or id(record))
    if identity in seen:
        return
    seen.add(identity)
    yield record
    for field in record._meta.concrete_fields:
        if not field.is_relation or not (field.many_to_one or field.one_to_one) or field.name == "school":
            continue
        try:
            related = getattr(record, field.name)
        except (AttributeError, record.__class__.DoesNotExist):
            continue
        if related is not None:
            yield from _related_records(related, seen)


class SchoolScopedSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicYear
        fields = "__all__"
        read_only_fields = ("id", "school", "created_at", "updated_at")

    def validate(self, attrs):
        attrs = super().validate(attrs)
        school_id = self.context["request"].user.school_id
        expected_roles = {"teacher": "teacher", "class_teacher": "teacher", "student": "student", "parent": "parent"}
        for field, value in attrs.items():
            if value is None:
                continue
            if hasattr(value, "school_id") and value.school_id != school_id:
                raise serializers.ValidationError({field: "This record belongs to another school."})
            if field in expected_roles and getattr(value, "role", None) != expected_roles[field]:
                raise serializers.ValidationError({field: f"Select an account with the {expected_roles[field]} role."})
            # Checking only the selected row's school_id is insufficient when its
            # own foreign keys point at another tenant (e.g. a local Subject linked
            # to a foreign Curriculum). Validate the complete related-record chain.
            for related in _related_records(value):
                related_school_id = getattr(related, "school_id", None)
                if related_school_id is not None and related_school_id != school_id:
                    raise serializers.ValidationError({
                        field: "This record references data belonging to another school."
                    })
        start = attrs.get("start_date")
        end = attrs.get("end_date")
        if start and end and end <= start:
            raise serializers.ValidationError({"end_date": "End date must be after start date."})
        year = attrs.get("academic_year")
        if year and start and (start < year.start_date or end and end > year.end_date):
            raise serializers.ValidationError("Term dates must fall within the selected academic year.")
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
