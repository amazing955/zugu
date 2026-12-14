import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { API_BASE_URL } from "../../services/api/client";
import { readAccessToken } from "../../services/secureTokens";
import { useAuthStore } from "../../store/authStore";

interface IncomingNotification {
  type: "notification";
  notification?: { id: number; title?: string; message?: string };
}

export function NotificationRealtime() {
  const userId = useAuthStore((state) => state.user?.id);
  const queryClient = useQueryClient();

  useEffect(() => {
    if (!userId) return;
    let mounted = true;
    let socket: WebSocket | null = null;
    let reconnectHandle: ReturnType<typeof setTimeout> | null = null;

    async function connect() {
      const token = await readAccessToken();
      if (!mounted || !token) return;
      const apiUrl = new URL(API_BASE_URL);
      const protocol = apiUrl.protocol === "https:" ? "wss:" : "ws:";
      socket = new WebSocket(
        `${protocol}//${apiUrl.host}/ws/notifications/?token=${encodeURIComponent(token)}`,
      );
      socket.onmessage = (event) => {
        try {
          const payload = JSON.parse(String(event.data)) as IncomingNotification;
          if (payload.type === "notification") {
            void queryClient.invalidateQueries({ queryKey: ["notifications", "list"] });
            void queryClient.invalidateQueries({ queryKey: ["notifications", "unread-count"] });
          }
        } catch {
          // Ignore malformed messages; the REST notification feed remains available.
        }
      };
      socket.onclose = () => {
        if (mounted) reconnectHandle = setTimeout(() => void connect(), 4000);
      };
      socket.onerror = () => socket?.close();
    }

    void connect();
    return () => {
      mounted = false;
      if (reconnectHandle) clearTimeout(reconnectHandle);
      if (socket && socket.readyState < WebSocket.CLOSING) socket.close();
    };
  }, [userId, queryClient]);

  return null;
}
