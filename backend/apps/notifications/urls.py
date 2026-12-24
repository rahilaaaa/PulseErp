from django.urls import path

from .controllers import feed, preferences


app_name = "notifications"

urlpatterns = [
    path("", feed.NotificationListView.as_view(), name="list"),
    path("unread-count/", feed.UnreadCountView.as_view(), name="unread-count"),
    path("read-all/", feed.MarkAllReadView.as_view(), name="read-all"),
    path("ws-ticket/", feed.WebSocketTicketView.as_view(), name="ws-ticket"),
    path("preferences/", preferences.PreferencesView.as_view(), name="preferences"),
    path("<int:pk>/read/", feed.MarkReadView.as_view(), name="read"),
    path("<int:pk>/unread/", feed.MarkUnreadView.as_view(), name="unread"),
]
