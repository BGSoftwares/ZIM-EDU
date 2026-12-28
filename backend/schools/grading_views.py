from decimal import Decimal, InvalidOperation
from html import escape

from django.db import transaction
from django.db.models import Avg, Count, Sum
from django.http import HttpResponse
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.audit import record_audit_event
from accounts.permissions import IsApprovedSchoolMember
from .academic_models import ParentStudentLink, TeacherAllocation
from .report_models import ReportCard
from .grading_models import GradingBand, GradingScale


def _scale_payload(scale):
    return {
        "id": scale.id, "name": scale.name, "is_default": scale.is_default,
        "bands": [{
            "id": band.id, "label": band.label,
            "minimum_percentage": str(band.minimum_percentage),
            "maximum_percentage": str(band.maximum_percentage),
            "description": band.description, "is_passing": band.is_passing,
        } for band in scale.bands.all()],
    }


class GradingScaleView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        scales = GradingScale.objects.filter(school_id=request.user.school_id).prefetch_related("bands")
        return Response([_scale_payload(scale) for scale in scales])

    @transaction.atomic
    def post(self, request):
        user = request.user
        if user.role != "school_admin":
            return Response({"detail": "Only school administrators can configure grading scales."}, status=403)
        name = str(request.data.get("name", "")).strip()[:100]
        bands = request.data.get("bands")
        if not name or not isinstance(bands, list) or not bands:
            return Response({"detail": "Provide a scale name and at least one grading band."}, status=400)
        parsed = []
        try:
            for item in bands:
                low = Decimal(str(item["minimum_percentage"]))
                high = Decimal(str(item["maximum_percentage"]))
                label = str(item["label"]).strip()[:20]
                if not label or not low.is_finite() or not high.is_finite() or low < 0 or high > 100 or low > high:
                    raise ValueError
                parsed.append((label, low, high, str(item.get("description", "")).strip()[:120], bool(item.get("is_passing", False))))
        except (KeyError, TypeError, ValueError, InvalidOperation):
            return Response({"detail": "Each band needs a label and valid percentage range between 0 and 100."}, status=400)
        parsed.sort(key=lambda item: item[1])
        if len({item[0].lower() for item in parsed}) != len(parsed) or any(parsed[i][2] >= parsed[i + 1][1] for i in range(len(parsed) - 1)):
            return Response({"detail": "Band labels must be unique and percentage ranges must not overlap."}, status=400)
        if GradingScale.objects.filter(school=user.school, name=name).exists():
            return Response({"detail": "A grading scale with this name already exists."}, status=409)
        scale = GradingScale.objects.create(school=user.school, name=name, is_default=bool(request.data.get("is_default", False)))
        GradingBand.objects.bulk_create([
            GradingBand(scale=scale, label=label, minimum_percentage=low, maximum_percentage=high, description=desc, is_passing=passing)
            for label, low, high, desc, passing in parsed
        ])
        record_audit_event(action="grading_scale.created", actor=user, school=user.school, target=scale, request=request)
        return Response(_scale_payload(scale), status=201)


class AcademicPerformanceAnalyticsView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        user = request.user
        if user.role not in ("school_admin", "teacher"):
            return Response({"detail": "Academic performance analytics are available to school administrators and teachers."}, status=403)
        qs = ReportCard.objects.filter(school_id=user.school_id, status=ReportCard.Status.PUBLISHED)
        term_id = request.query_params.get("term")
        class_id = request.query_params.get("class")
        if term_id:
            qs = qs.filter(term_id=term_id)
        if class_id:
            qs = qs.filter(class_group_id=class_id)
        if user.role == "teacher":
            allocated = TeacherAllocation.objects.filter(school_id=user.school_id, teacher=user).values_list("class_group_id", flat=True)
            qs = qs.filter(class_group_id__in=allocated)
        cards = list(qs.select_related("class_group", "term").prefetch_related("subject_results"))
        by_class = {}
        for card in cards:
            results = list(card.subject_results.all())
            maximum = sum((row.maximum_marks for row in results), Decimal("0"))
            obtained = sum((row.marks_obtained for row in results), Decimal("0"))
            if maximum <= 0:
                continue
            percentage = obtained * Decimal("100") / maximum
            entry = by_class.setdefault(card.class_group_id, {"class_name": card.class_group.name, "term": card.term.name, "learners": 0, "total_percentage": Decimal("0"), "highest": Decimal("0"), "lowest": Decimal("100")})
            entry["learners"] += 1
            entry["total_percentage"] += percentage
            entry["highest"] = max(entry["highest"], percentage)
            entry["lowest"] = min(entry["lowest"], percentage)
        rows = [{
            "class_name": item["class_name"], "term": item["term"], "learners": item["learners"],
            "average_percentage": str((item["total_percentage"] / item["learners"]).quantize(Decimal("0.01"))),
            "highest_percentage": str(item["highest"].quantize(Decimal("0.01"))),
            "lowest_percentage": str(item["lowest"].quantize(Decimal("0.01"))),
        } for item in by_class.values() if item["learners"]]
        return Response({"published_report_cards": len(cards), "classes": rows})


class ReportCardPrintView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request, report_card_id):
        card = ReportCard.objects.filter(id=report_card_id, school_id=request.user.school_id).select_related(
            "student", "school", "class_group__grade", "academic_year", "term"
        ).prefetch_related("subject_results__subject").first()
        if not card:
            return Response({"detail": "Report card not found."}, status=404)
        user = request.user
        allowed = user.role == "school_admin"
        if user.role == "teacher":
            allowed = TeacherAllocation.objects.filter(school_id=user.school_id, teacher=user, class_group=card.class_group).exists()
        elif user.role == "student":
            allowed = card.student_id == user.id and card.status == ReportCard.Status.PUBLISHED
        elif user.role == "parent":
            allowed = card.status == ReportCard.Status.PUBLISHED and ParentStudentLink.objects.filter(school_id=user.school_id, parent=user, student=card.student).exists()
        if not allowed:
            return Response({"detail": "Report card not found or access denied."}, status=404)
        if user.role in ("student", "parent") and card.status != ReportCard.Status.PUBLISHED:
            return Response({"detail": "Report card is not published."}, status=404)
        rows = []
        total_obtained = Decimal("0")
        total_maximum = Decimal("0")
        for result in card.subject_results.select_related("subject").all():
            total_obtained += result.marks_obtained
            total_maximum += result.maximum_marks
            percent = result.marks_obtained * Decimal("100") / result.maximum_marks
            rows.append(f"<tr><td>{escape(result.subject.name)}</td><td>{result.marks_obtained}</td><td>{result.maximum_marks}</td><td>{percent.quantize(Decimal('0.01'))}%</td><td>{escape(result.teacher_remarks)}</td></tr>")
        average = (total_obtained * Decimal("100") / total_maximum).quantize(Decimal("0.01")) if total_maximum else None
        scale = GradingScale.objects.filter(school_id=user.school_id, is_default=True).prefetch_related("bands").first()
        grade = "Not graded"
        if average is not None and scale:
            band = next((b for b in scale.bands.all() if b.minimum_percentage <= average <= b.maximum_percentage), None)
            if band:
                grade = f"{band.label} — {band.description}" if band.description else band.label
        status = "PUBLISHED" if card.status == ReportCard.Status.PUBLISHED else "DRAFT — NOT OFFICIAL"
        html = f"""<!doctype html><html><head><meta charset="utf-8"><title>Report card - {escape(card.student.get_full_name() or card.student.username)}</title>
<style>body{{font:14px Arial,sans-serif;color:#172033;margin:32px}}header{{text-align:center;border-bottom:2px solid #243b63;padding-bottom:16px}}h1{{margin:0}}.meta{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:20px 0}}table{{width:100%;border-collapse:collapse;margin:20px 0}}th,td{{border:1px solid #aab2bf;padding:9px;text-align:left}}th{{background:#edf1f7}}.comments{{margin-top:18px;line-height:1.6}}.status{{font-weight:bold;text-align:right}}@media print{{body{{margin:12mm}}.no-print{{display:none}}}}</style></head><body>
<header><h1>{escape(card.school.name)}</h1><p>ACADEMIC REPORT CARD</p><div class="status">{status}</div></header>
<div class="meta"><div><b>Learner:</b> {escape(card.student.get_full_name() or card.student.username)}</div><div><b>Class:</b> {escape(card.class_group.name)}</div><div><b>Grade:</b> {escape(card.class_group.grade.name)}</div><div><b>Academic year:</b> {escape(card.academic_year.name)}</div><div><b>Term:</b> {escape(card.term.name)}</div><div><b>Overall average:</b> {f"{average}%" if average is not None else "Pending"}</div><div><b>Grade:</b> {escape(grade)}</div></div>
<table><thead><tr><th>Subject</th><th>Mark</th><th>Out of</th><th>Percentage</th><th>Teacher remarks</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<div class="comments"><p><b>Teacher comment:</b> {escape(card.teacher_comment or "—")}</p><p><b>Headmaster comment:</b> {escape(card.headmaster_comment or "—")}</p></div>
<p><small>Generated from ZIM EDU. {f"Published {card.published_at:%d %b %Y %H:%M}" if card.published_at else "This is an unpublished draft."}</small></p>
<button class="no-print" onclick="window.print()">Print / Save as PDF</button></body></html>"""
        return HttpResponse(html, content_type="text/html; charset=utf-8")
