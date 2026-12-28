import httpx
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from apps.core_api import client


@require_POST
def members(request):
    body = {key: request.POST.get(key) for key in ("action", "name")}
    try:
        client.call(request, "POST", "/crm/contacts/members", json=body)
    except client.CoreError as exc:
        if exc.status in (401, 403):
            return JsonResponse({"error": exc.message}, status=exc.status)
        messages.error(request, exc.message)
    except httpx.RequestError:
        messages.error(request, "ارتباط برقرار نشد. صفحه را تازه کنید.")
    else:
        messages.success(request, "فهرست اعضای فروش به‌روز شد.")
    return redirect("/sales-contacts?members=1")


@require_POST
def assign_contact(request, pk):
    body = {key: request.POST.get(key) for key in ("assignee", "previous")}
    try:
        data = client.call(request, "POST", f"/crm/contacts/{pk}/assignment", json=body)
    except client.CoreError as exc:
        return JsonResponse({"error": exc.message}, status=exc.status)
    except httpx.RequestError:
        return JsonResponse({"error": "ارتباط برقرار نشد. صفحه را تازه کنید."}, status=503)
    return JsonResponse(data, headers={"Cache-Control": "no-store"})
