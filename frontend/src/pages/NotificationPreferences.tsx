import { useEffect, useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { notificationsApi, telegramApi } from '../api/client';
import type { TelegramBindCode } from '../api/client';

const NOTIFICATION_TYPES = [
  { key: 'order_status',         label: 'Order status',          description: 'When an order request is approved, ordered, or received.' },
  { key: 'chore_reminder',       label: 'Chore reminders',       description: 'When a chore assigned to you is due.' },
  { key: 'experiment_milestone', label: 'Experiment milestones', description: 'When an experiment you ran is completed.' },
  { key: 'low_stock',            label: 'Low stock alerts',      description: 'When a part drops below its reorder threshold.' },
  { key: 'system',               label: 'System notifications',  description: 'Password changes, account updates.' },
];

const CHANNELS = [
  { key: 'in_app',   label: 'In-app',  alwaysOn: true,  comingSoon: false },
  { key: 'telegram', label: 'Telegram', alwaysOn: false, comingSoon: false },
  { key: 'sms',      label: 'SMS',      alwaysOn: false, comingSoon: true  },
];

export default function NotificationPreferences() {
  const queryClient = useQueryClient();
  const [prefs, setPrefs] = useState<Record<string, Record<string, boolean>>>({});
  const [quietStart, setQuietStart] = useState('');
  const [quietEnd, setQuietEnd] = useState('');
  const [saved, setSaved] = useState(false);

  const { data: existing } = useQuery({
    queryKey: ['notifications', 'preferences'],
    queryFn: () => notificationsApi.getPreferences(),
    select: (res) => res.data.data,
  });

  useEffect(() => {
    if (existing) {
      setPrefs(existing.preferences);
      setQuietStart(existing.quiet_hours_start ?? '');
      setQuietEnd(existing.quiet_hours_end ?? '');
    }
  }, [existing]);

  const mutation = useMutation({
    mutationFn: () =>
      notificationsApi.updatePreferences({
        preferences: prefs,
        quiet_hours_start: quietStart || null,
        quiet_hours_end: quietEnd || null,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['notifications', 'preferences'] });
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    },
  });

  function toggleChannel(typeKey: string, channelKey: string, value: boolean) {
    setPrefs((prev) => ({
      ...prev,
      [typeKey]: { ...(prev[typeKey] ?? {}), [channelKey]: value },
    }));
  }

  return (
    <div className="max-w-2xl mx-auto">
      <h1 className="mb-2 text-2xl font-bold text-gray-900">Notification Preferences</h1>
      <p className="mb-6 text-sm text-gray-500">
        Choose how you want to be notified for each event type.
      </p>

      {/* Per-type toggles */}
      <div className="rounded-lg border border-gray-200 bg-white divide-y divide-gray-100">
        {/* Header row */}
        <div className="flex items-center px-4 py-2 text-xs font-semibold uppercase tracking-wide text-gray-500">
          <div className="flex-1">Event</div>
          {CHANNELS.map((ch) => (
            <div key={ch.key} className="w-20 text-center">{ch.label}</div>
          ))}
        </div>

        {NOTIFICATION_TYPES.map((type) => (
          <div key={type.key} className="flex items-center px-4 py-3">
            <div className="flex-1">
              <p className="text-sm font-medium text-gray-800">{type.label}</p>
              <p className="text-xs text-gray-500">{type.description}</p>
            </div>
            {CHANNELS.map((ch) => (
              <div key={ch.key} className="flex w-20 justify-center">
                {ch.comingSoon ? (
                  <span className="text-xs text-gray-400 italic">Soon</span>
                ) : ch.alwaysOn ? (
                  <input type="checkbox" checked disabled className="rounded border-gray-300 opacity-50" />
                ) : (
                  <input
                    type="checkbox"
                    checked={prefs[type.key]?.[ch.key] ?? false}
                    onChange={(e) => toggleChannel(type.key, ch.key, e.target.checked)}
                    className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                  />
                )}
              </div>
            ))}
          </div>
        ))}
      </div>

      {/* Quiet hours */}
      <div className="mt-6 rounded-lg border border-gray-200 bg-white p-4">
        <h2 className="mb-1 text-sm font-semibold text-gray-800">Quiet Hours</h2>
        <p className="mb-3 text-xs text-gray-500">
          No notifications will be sent during this window. Leave blank to disable.
        </p>
        <div className="flex items-center gap-3">
          <label className="text-sm text-gray-600">
            From
            <input
              type="time"
              value={quietStart}
              onChange={(e) => setQuietStart(e.target.value)}
              className="ml-2 rounded border-gray-300 text-sm"
            />
          </label>
          <label className="text-sm text-gray-600">
            To
            <input
              type="time"
              value={quietEnd}
              onChange={(e) => setQuietEnd(e.target.value)}
              className="ml-2 rounded border-gray-300 text-sm"
            />
          </label>
        </div>
      </div>

      {/* Save */}
      <div className="mt-6 flex items-center gap-3">
        <button
          type="button"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending}
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {mutation.isPending ? 'Saving…' : 'Save preferences'}
        </button>
        {saved && <span className="text-sm text-green-600">Saved ✓</span>}
      </div>

      <TelegramConnect />
    </div>
  );
}


function TelegramConnect() {
  const queryClient = useQueryClient();
  const [pending, setPending] = useState<TelegramBindCode | null>(null);

  const statusQuery = useQuery({
    queryKey: ['notifications', 'telegram', 'status'],
    queryFn: () => telegramApi.status(),
    select: (res) => res.data.data,
    // Poll every 5s while a bind code is outstanding so the UI flips to
    // "connected" automatically once the user pastes /start to the bot.
    refetchInterval: pending ? 5000 : false,
  });

  const bindCodeMutation = useMutation({
    mutationFn: () => telegramApi.createBindCode(),
    onSuccess: (res) => setPending(res.data.data),
  });

  const unbindMutation = useMutation({
    mutationFn: () => telegramApi.unbind(),
    onSuccess: () => {
      setPending(null);
      queryClient.invalidateQueries({ queryKey: ['notifications', 'telegram', 'status'] });
    },
  });

  const status = statusQuery.data;

  // When status flips to bound while a code is outstanding, clear the code.
  useEffect(() => {
    if (status?.bound && pending) setPending(null);
  }, [status?.bound, pending]);

  const botConfigured = !!status?.bot_username;

  return (
    <div className="mt-6 rounded-lg border border-gray-200 bg-white p-4">
      <h2 className="mb-1 text-sm font-semibold text-gray-800">Telegram</h2>
      <p className="mb-3 text-xs text-gray-500">
        Receive notifications as DMs from the BenchBuddy bot.
      </p>

      {!botConfigured && (
        <div className="rounded border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
          The Telegram bot isn't configured on this server yet. Ask an admin to set
          <code className="mx-1 rounded bg-amber-100 px-1">TELEGRAM_BOT_TOKEN</code>
          and
          <code className="mx-1 rounded bg-amber-100 px-1">TELEGRAM_BOT_USERNAME</code>.
        </div>
      )}

      {status?.bound ? (
        <div className="flex items-center gap-3">
          <span className="inline-flex items-center rounded-full bg-green-100 px-2.5 py-0.5 text-xs font-medium text-green-800">
            Connected
          </span>
          <button
            type="button"
            onClick={() => unbindMutation.mutate()}
            disabled={unbindMutation.isPending}
            className="rounded-md border border-gray-300 px-3 py-1 text-xs font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
          >
            {unbindMutation.isPending ? 'Disconnecting…' : 'Disconnect'}
          </button>
        </div>
      ) : pending ? (
        <div className="space-y-3 text-sm">
          <p className="text-gray-700">
            Open Telegram and send this code to the bot. The page will refresh
            once you're connected.
          </p>
          <div className="flex items-center gap-2">
            <code className="flex-1 truncate rounded bg-gray-100 px-2 py-1 font-mono text-xs">
              {pending.code}
            </code>
            <button
              type="button"
              onClick={() => navigator.clipboard.writeText(pending.code)}
              className="rounded-md border border-gray-300 px-2 py-1 text-xs font-medium text-gray-700 hover:bg-gray-50"
            >
              Copy
            </button>
            {pending.deeplink && (
              <a
                href={pending.deeplink}
                target="_blank"
                rel="noreferrer"
                className="rounded-md bg-blue-600 px-2 py-1 text-xs font-medium text-white hover:bg-blue-700"
              >
                Open in Telegram
              </a>
            )}
          </div>
          <p className="text-xs text-gray-500">
            Code expires {new Date(pending.expires_at).toLocaleTimeString()}.
            If you don't have the deeplink, DM the bot and send
            <code className="mx-1 rounded bg-gray-100 px-1">/start {pending.code}</code>.
          </p>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => bindCodeMutation.mutate()}
          disabled={bindCodeMutation.isPending}
          className="rounded-md bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {bindCodeMutation.isPending ? 'Generating…' : 'Connect Telegram'}
        </button>
      )}
    </div>
  );
}
