from django.http import JsonResponse
from django.middleware.csrf import get_token
from rest_framework import permissions
from rest_framework.views import APIView


class CsrfTokenView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request):
        return JsonResponse({"csrfToken": get_token(request)})
