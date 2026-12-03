import { useCallback, useEffect, useState } from "react";
import { Bell, CheckCheck } from "lucide-react";
import { EmptyState, ErrorBanner, LoadingSpinner, PageHeader } from "../../components/common/StateViews";
import { StatusBadge } from "../../components/common/StatusBadge";
import { useToast } from "../../context/ToastContext";
import { notificationService } from "../../services/notificationService";
import { extractErrorMessage, formatDateTime } from "../../utils/formatters";

export function NotificationsPage() {
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [filterUnread, setFilterUnread] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await notificationService.list({
        is_read: filterUnread ? "false" : undefined,
        page_size: 50,
      });
      setItems(res.data || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [filterUnread]);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  const handleMarkRead = async (id) => {
    try {
      await notificationService.markRead(id);
      setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
      window.dispatchEvent(new Event("notifications:updated"));
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const handleMarkAll = async () => {
    try {
      await notificationService.markAllRead();
      toast.success("All notifications marked as read.");
      loadNotifications();
      window.dispatchEvent(new Event("notifications:updated"));
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Notification Center"
        subtitle="Low-stock alerts, order updates, and scheduled sales summaries"
        actions={
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-2 text-sm text-slate-200">
              <input
                type="checkbox"
                checked={filterUnread}
                onChange={(e) => setFilterUnread(e.target.checked)}
                className="rounded border-white/15"
              />
              Unread only
            </label>
            <button
              type="button"
              onClick={handleMarkAll}
              className="inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-white/10 px-3.5 py-2 text-sm font-medium text-slate-200 hover:bg-white/10"
            >
              <CheckCheck className="h-4 w-4" /> Mark All Read
            </button>
          </div>
        }
      />

      <ErrorBanner message={error} onRetry={loadNotifications} />

      {loading ? (
        <LoadingSpinner label="Loading notifications..." />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Bell}
          title="You're all caught up"
          description="No notifications match your current filter."
        />
      ) : (
        <div className="space-y-3">
          {items.map((n) => (
            <div
              key={n.id}
              className={`glass-card flex flex-col justify-between gap-3 p-4 transition-all duration-200 sm:flex-row sm:items-center ${
                n.is_read ? "border-white/15 bg-slate-900/45" : "border-cyan-400/35 bg-cyan-500/10"
              }`}
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2.5">
                  <StatusBadge value={n.notification_type} />
                  <h3 className="text-sm font-semibold text-white">{n.title}</h3>
                  {!n.is_read && (
                    <span className="h-2 w-2 rounded-full bg-cyan-600" title="Unread" />
                  )}
                </div>
                <p className="whitespace-pre-line text-sm text-slate-300">{n.message}</p>
                <p className="text-xs text-slate-400">
                  {formatDateTime(n.created_at)} {n.email_sent ? "· Email sent" : ""}
                </p>
              </div>
              {!n.is_read && (
                <button
                  type="button"
                  onClick={() => handleMarkRead(n.id)}
                  className="shrink-0 rounded-lg border border-white/15 bg-white/10 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-white/10"
                >
                  Mark Read
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
