from rest_framework.response import Response


def list_response(rows, **extra):
    """Every row in one response, as {"count", "results"} plus any extra keys."""
    return Response({"count": len(rows), "results": rows, **extra})


class ListResultsMixin:
    """Makes a DRF list view answer with list_response."""

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        return list_response(self.get_serializer(queryset, many=True).data)
