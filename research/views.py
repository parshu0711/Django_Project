from core.mixins import CrudCreateView, CrudDetailView, CrudListView, CrudUpdateView

from .models import FieldLog

LOG_FIELDS = ["station", "log_date", "location", "activity", "data_collected"]


class LogBase:
    model = FieldLog
    url_base = "research:log"


class LogList(LogBase, CrudListView):
    title = "Field logs"
    subtitle = "Daily records of field work, samples and datasets"
    related = ("station", "author")
    columns = (
        ("Log", "__str__"), ("Date", "log_date"), ("Station", "station"), ("Location", "location"),
        ("Activity", "activity"), ("Author", "author"),
    )
    search_fields = ("activity", "data_collected", "location")


class LogCreate(LogBase, CrudCreateView):
    fields = LOG_FIELDS
    user_field = "author"


class LogUpdate(LogBase, CrudUpdateView):
    fields = LOG_FIELDS


class LogDetail(LogBase, CrudDetailView):
    pass
