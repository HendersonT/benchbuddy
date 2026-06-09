import { useEffect, useRef, useCallback } from 'react';
import { useQueryClient } from '@tanstack/react-query';

/**
 * useNotificationWebSocket — connects to WS /api/v1/ws/notifications.
 *
 * Authentication uses a single-use ticket to keep credentials off the query
 * string (and therefore out of reverse-proxy access logs / browser history):
 *
 *   1. POST /api/v1/auth/ws-ticket  (cookie carries auth)  → {ticket, expires_in}
 *   2. WS /api/v1/ws/notifications?ticket=<opaque>
 *
 * On receiving a notification message the hook invalidates React Query
 * caches so the UI updates in real time.  Falls back gracefully to polling
 * (already in NotificationBell) when disconnected.
 */

/** Fetch a fresh single-use WS ticket from the API. Cookie carries auth. */
async function fetchWsTicket(): Promise<string | null> {
  try {
    const res = await fetch('/api/v1/auth/ws-ticket', {
      method: 'POST',
      credentials: 'include',
    });
    if (!res.ok) return null;
    const body = await res.json();
    return body?.data?.ticket ?? null;
  } catch {
    return null;
  }
}

export function useNotificationWebSocket() {
  const queryClient = useQueryClient();
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const reconnectAttemptsRef = useRef(0);
  const maxReconnectDelay = 30_000;

  const connect = useCallback(async () => {
    // Obtain a short-lived single-use ticket before opening the socket.
    // Auth is carried by the bb_access cookie — no need to read a token from JS.
    const ticket = await fetchWsTicket();
    if (!ticket) {
      scheduleReconnect();
      return;
    }

    // Build WebSocket URL — ticket instead of JWT token
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/api/v1/ws/notifications?ticket=${encodeURIComponent(ticket)}`;

    try {
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        reconnectAttemptsRef.current = 0;
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === 'notification') {
            // Invalidate notification queries to trigger re-renders
            queryClient.invalidateQueries({ queryKey: ['notifications', 'unread-count'] });
            queryClient.invalidateQueries({ queryKey: ['notifications', 'dropdown'] });
            queryClient.invalidateQueries({ queryKey: ['notifications'] });
          }
        } catch {
          // Ignore non-JSON messages (e.g., pong)
        }
      };

      ws.onclose = (event) => {
        wsRef.current = null;
        // Don't reconnect on auth failure (4001) — the JWT itself may be invalid
        if (event.code === 4001) return;
        scheduleReconnect();
      };

      ws.onerror = () => {
        // onclose will fire after onerror
      };
    } catch {
      scheduleReconnect();
    }
  }, [queryClient]); // eslint-disable-line react-hooks/exhaustive-deps

  const scheduleReconnect = useCallback(() => {
    if (reconnectTimerRef.current) return;
    const attempts = reconnectAttemptsRef.current;
    const delay = Math.min(1000 * Math.pow(2, attempts), maxReconnectDelay);
    reconnectAttemptsRef.current = attempts + 1;

    reconnectTimerRef.current = setTimeout(() => {
      reconnectTimerRef.current = null;
      connect();
    }, delay);
  }, [connect]);

  useEffect(() => {
    connect();

    return () => {
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [connect]);

  // Send periodic pings to keep connection alive
  useEffect(() => {
    const pingInterval = setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send('ping');
      }
    }, 30_000);

    return () => clearInterval(pingInterval);
  }, []);
}
