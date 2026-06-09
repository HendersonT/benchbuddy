import type { Transaction } from '../../api/client';

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

interface TransactionHistoryProps {
  transactions: Transaction[];
  isLoading: boolean;
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function formatDateTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

function TransactionTypeBadge({ type }: { type: string }) {
  const styles: Record<string, string> = {
    received: 'bg-green-100 text-green-800',
    consumed: 'bg-red-100 text-red-800',
    adjusted: 'bg-blue-100 text-blue-800',
    moved: 'bg-purple-100 text-purple-800',
    expired: 'bg-gray-100 text-gray-800',
  };
  const cls = styles[type] ?? 'bg-gray-100 text-gray-800';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}
    >
      {type}
    </span>
  );
}

// ---------------------------------------------------------------------------
// Skeleton rows
// ---------------------------------------------------------------------------

function SkeletonRows() {
  return (
    <>
      {Array.from({ length: 5 }).map((_, i) => (
        <tr key={i} className="animate-pulse">
          <td className="px-4 py-3">
            <div className="h-4 w-16 rounded bg-gray-200" />
          </td>
          <td className="px-4 py-3">
            <div className="h-4 w-12 rounded bg-gray-200" />
          </td>
          <td className="px-4 py-3">
            <div className="h-4 w-32 rounded bg-gray-200" />
          </td>
          <td className="px-4 py-3">
            <div className="h-4 w-20 rounded bg-gray-200" />
          </td>
          <td className="px-4 py-3">
            <div className="h-4 w-28 rounded bg-gray-200" />
          </td>
        </tr>
      ))}
    </>
  );
}

// ---------------------------------------------------------------------------
// TransactionHistory component
// ---------------------------------------------------------------------------

export default function TransactionHistory({
  transactions,
  isLoading,
}: TransactionHistoryProps) {
  if (!isLoading && transactions.length === 0) {
    return (
      <div className="rounded-lg border border-gray-200 bg-white py-8 text-center">
        <p className="text-sm text-gray-500">No transactions recorded yet.</p>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-gray-200">
          <thead className="bg-gray-50">
            <tr>
              <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                Type
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                Quantity
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                Reason
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                By
              </th>
              <th className="px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-gray-500">
                Date
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {isLoading ? (
              <SkeletonRows />
            ) : (
              transactions.map((txn) => (
                <tr key={txn.id}>
                  <td className="whitespace-nowrap px-4 py-3 text-sm">
                    <TransactionTypeBadge type={txn.transaction_type} />
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm font-medium text-gray-900">
                    {txn.quantity > 0 ? '+' : ''}
                    {txn.quantity}
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-500">
                    {txn.reason || '--'}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-500">
                    {txn.performed_by || '--'}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-sm text-gray-400">
                    {formatDateTime(txn.created_at)}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
