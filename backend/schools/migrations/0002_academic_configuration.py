import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def common():
    return [
        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("updated_at", models.DateTimeField(auto_now=True)),
        ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="schools.school")),
    ]


def fk(name, target, related_name, on_delete=django.db.models.deletion.CASCADE, **kwargs):
    return (name, models.ForeignKey(on_delete=on_delete, related_name=related_name, to=target, **kwargs))


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0003_school_rejected_status"),
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(name="AcademicYear", fields=common() + [
            ("name", models.CharField(max_length=40)),
            ("start_date", models.DateField()),
            ("end_date", models.DateField()),
            ("is_current", models.BooleanField(default=False)),
        ], options={"ordering": ["-start_date"]}),
        migrations.CreateModel(name="Curriculum", fields=common() + [
            ("name", models.CharField(max_length=120)),
            ("code", models.SlugField(max_length=60)),
            ("pathway", models.CharField(choices=[("zimsec", "ZIMSEC"), ("cambridge", "Cambridge"), ("other", "Other")], default="zimsec", max_length=20)),
            ("description", models.TextField(blank=True)),
            ("is_active", models.BooleanField(default=True)),
        ], options={"ordering": ["name"]}),
        migrations.CreateModel(name="Term", fields=common() + [
            fk("academic_year", "schools.academicyear", "terms"),
            ("name", models.CharField(max_length=60)),
            ("sequence", models.PositiveSmallIntegerField()),
            ("start_date", models.DateField()),
            ("end_date", models.DateField()),
        ], options={"ordering": ["academic_year", "sequence"]}),
        migrations.CreateModel(name="EducationLevel", fields=common() + [
            fk("curriculum", "schools.curriculum", "levels"),
            ("name", models.CharField(max_length=100)),
            ("sequence", models.PositiveSmallIntegerField(default=1)),
        ], options={"ordering": ["sequence", "name"]}),
        migrations.CreateModel(name="Grade", fields=common() + [
            fk("level", "schools.educationlevel", "grades"),
            ("name", models.CharField(max_length=80)),
            ("sequence", models.PositiveSmallIntegerField(default=1)),
        ], options={"ordering": ["sequence", "name"]}),
        migrations.CreateModel(name="Subject", fields=common() + [
            fk("curriculum", "schools.curriculum", "subjects"),
            ("name", models.CharField(max_length=120)),
            ("code", models.CharField(blank=True, max_length=30)),
            ("description", models.TextField(blank=True)),
            ("is_active", models.BooleanField(default=True)),
        ], options={"ordering": ["name"]}),
        migrations.CreateModel(name="Topic", fields=common() + [
            fk("subject", "schools.subject", "topics"),
            ("name", models.CharField(max_length=180)),
            ("sequence", models.PositiveSmallIntegerField(default=1)),
            ("description", models.TextField(blank=True)),
        ], options={"ordering": ["sequence", "name"]}),
        migrations.CreateModel(name="LearningObjective", fields=common() + [
            fk("topic", "schools.topic", "objectives"),
            ("code", models.CharField(blank=True, max_length=40)),
            ("description", models.TextField()),
            ("sequence", models.PositiveSmallIntegerField(default=1)),
        ], options={"ordering": ["sequence", "id"]}),
        migrations.CreateModel(name="ClassGroup", fields=common() + [
            fk("academic_year", "schools.academicyear", "classes", django.db.models.deletion.PROTECT),
            fk("grade", "schools.grade", "classes", django.db.models.deletion.PROTECT),
            ("name", models.CharField(max_length=100)),
            ("capacity", models.PositiveSmallIntegerField(default=40)),
            ("is_active", models.BooleanField(default=True)),
            ("class_teacher", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="lead_classes", to=settings.AUTH_USER_MODEL)),
        ], options={"ordering": ["grade", "name"]}),
        migrations.CreateModel(name="Enrollment", fields=common() + [
            ("enrolled_on", models.DateField()),
            ("status", models.CharField(choices=[("active", "Active"), ("completed", "Completed"), ("withdrawn", "Withdrawn")], default="active", max_length=16)),
            fk("student", settings.AUTH_USER_MODEL, "academic_enrollments", django.db.models.deletion.PROTECT),
            fk("class_group", "schools.classgroup", "enrollments", django.db.models.deletion.PROTECT),
        ]),
        migrations.CreateModel(name="TeacherAllocation", fields=common() + [
            fk("teacher", settings.AUTH_USER_MODEL, "teaching_allocations", django.db.models.deletion.PROTECT),
            fk("class_group", "schools.classgroup", "teacher_allocations"),
            fk("subject", "schools.subject", "teacher_allocations", django.db.models.deletion.PROTECT),
        ]),
        migrations.CreateModel(name="ParentStudentLink", fields=common() + [
            ("relationship", models.CharField(blank=True, max_length=40)),
            ("is_primary_contact", models.BooleanField(default=False)),
            fk("parent", settings.AUTH_USER_MODEL, "linked_learners", django.db.models.deletion.PROTECT),
            fk("student", settings.AUTH_USER_MODEL, "linked_guardians", django.db.models.deletion.PROTECT),
        ]),
        migrations.AddConstraint(model_name="academicyear", constraint=models.UniqueConstraint(fields=("school", "name"), name="uniq_academic_year_school_name")),
        migrations.AddConstraint(model_name="academicyear", constraint=models.UniqueConstraint(condition=models.Q(("is_current", True)), fields=("school",), name="uniq_current_year_per_school")),
        migrations.AddConstraint(model_name="term", constraint=models.UniqueConstraint(fields=("academic_year", "sequence"), name="uniq_term_sequence_year")),
        migrations.AddConstraint(model_name="term", constraint=models.UniqueConstraint(fields=("academic_year", "name"), name="uniq_term_name_year")),
        migrations.AddConstraint(model_name="curriculum", constraint=models.UniqueConstraint(fields=("school", "code"), name="uniq_curriculum_code_school")),
        migrations.AddConstraint(model_name="educationlevel", constraint=models.UniqueConstraint(fields=("curriculum", "name"), name="uniq_level_name_curriculum")),
        migrations.AddConstraint(model_name="grade", constraint=models.UniqueConstraint(fields=("level", "name"), name="uniq_grade_name_level")),
        migrations.AddConstraint(model_name="subject", constraint=models.UniqueConstraint(fields=("curriculum", "name"), name="uniq_subject_name_curriculum")),
        migrations.AddConstraint(model_name="topic", constraint=models.UniqueConstraint(fields=("subject", "name"), name="uniq_topic_name_subject")),
        migrations.AddConstraint(model_name="classgroup", constraint=models.UniqueConstraint(fields=("academic_year", "name"), name="uniq_class_name_year")),
        migrations.AddConstraint(model_name="enrollment", constraint=models.UniqueConstraint(fields=("student", "class_group"), name="uniq_student_class_enrollment")),
        migrations.AddConstraint(model_name="teacherallocation", constraint=models.UniqueConstraint(fields=("teacher", "class_group", "subject"), name="uniq_teacher_class_subject")),
        migrations.AddConstraint(model_name="parentstudentlink", constraint=models.UniqueConstraint(fields=("parent", "student"), name="uniq_parent_student_link")),
    ]
