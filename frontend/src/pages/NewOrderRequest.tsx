import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import api, { orderingApi } from '../api/client';
import type { ApiResponse, Part } from '../api/client';
import { RichMarkdownEditor } from '../components/common/RichMarkdownEditor';

export default function NewOrderRequest() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const partIdParam = searchParams.get('part_id');

  const [description, setDescription] = useState('');
  const [quantity, setQuantity] = useState(1);
  const [justification, setJustification] = useState('');
  const [urgency, setUrgency] = useState('routine');
  const [prefilled, setPrefilled] = useState(false);

  const partQuery = useQuery({
    queryKey: ['part', partIdParam],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Part>>(`/parts/${partIdParam}`);
      return res.data;
    },
    enabled: !!partIdParam,
  });

  const part = partQuery.data?.data;

  const quotaQuery = useQuery({
    queryKey: ['urgent-quota'],
    queryFn: async () => {
      const { data } = await orderingApi.urgentQuota();
      return data.data;
    },
  });

  const quota = quotaQuery.data;
  const urgentDisabled = !!quota && quota.remaining === 0;
  const urgentDisabledTitle = urgentDisabled
    ? `You have reached the monthly cap of ${quota?.limit} urgent/critical requests. Resets ${quota?.resets_on}.`
    : undefined;

  useEffect(() => {
    if (part && !prefilled) {
      const ipnSuffix = part.ipn ? ` (${part.ipn})` : '';
      setDescription(`${part.name}${ipnSuffix}`);
      setPrefilled(true);
    }
  }, [part, prefilled]);

  const mutation = useMutation({
    mutationFn: async () => {
      const body: Record<string, unknown> = {
        description,
        quantity,
        justification: justification || undefined,
        urgency,
      };
      if (partIdParam) body.part_id = partIdParam;
      const res = await api.post('/ordering/requests', body);
      return res.data;
    },
    onSuccess: (data) => {
      navigate(`/orders/${data.data.id}`);
    },
  });

  let errorMessage: string | null = null;
  if (mutation.error) {
    const err = mutation.error as {
      response?: { data?: { errors?: { code?: string; message?: string }[] } };
    };
    const serverError = err.response?.data?.errors?.[0];
    errorMessage = serverError?.message || 'Failed to create request. Please try again.';
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">New Order Request</h1>
        <p className="text-sm text-gray-500">Submit a request to order lab supplies</p>
      </div>

      {part && (
        <div className="rounded-lg border border-blue-200 bg-blue-50 p-3">
          <p className="text-sm text-blue-900">
            Linked to inventory item:{' '}
            <span className="font-medium">{part.name}</span>
            {part.ipn && <span className="text-blue-700"> · {part.ipn}</span>}
          </p>
        </div>
      )}

      <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Description *</label>
          <input
            type="text"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="What do you need to order?"
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Quantity *</label>
            <input
              type="number"
              min={1}
              value={quantity}
              onChange={(e) => setQuantity(Number(e.target.value))}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Urgency</label>
            <select
              value={urgency}
              onChange={(e) => setUrgency(e.target.value)}
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            >
              <option value="routine">Routine</option>
              <option value="urgent" disabled={urgentDisabled} title={urgentDisabledTitle}>
                Urgent
              </option>
              <option value="critical" disabled={urgentDisabled} title={urgentDisabledTitle}>
                Critical
              </option>
            </select>
            {quota && (
              <p className="mt-1 text-xs text-gray-500">
                You have {quota.remaining} of {quota.limit} urgent/critical requests left this month
              </p>
            )}
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Justification (optional)</label>
          <RichMarkdownEditor
            value={justification}
            onChange={setJustification}
            minHeight={100}
            placeholder="Optional — why is this needed? Type [[ to link to a lab entity"
          />
        </div>

        {errorMessage && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-3">
            <p className="text-sm text-red-800">{errorMessage}</p>
          </div>
        )}

        <div className="flex gap-2">
          <button
            onClick={() => mutation.mutate()}
            disabled={!description || quantity < 1 || mutation.isPending}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {mutation.isPending ? 'Submitting...' : 'Submit Request'}
          </button>
          <button
            onClick={() => navigate('/orders')}
            className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
}
