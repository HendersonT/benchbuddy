import { useParams, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, ChecklistDetail } from '../api/client';
import { MarkdownView } from '../components/common/MarkdownView';
import { BacklinksPanel } from '../components/common/BacklinksPanel';

export default function OnboardingDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const query = useQuery({
    queryKey: ['onboarding-checklist', id],
    queryFn: async () => {
      const res = await api.get<ApiResponse<ChecklistDetail>>(`/onboarding/checklists/${id}`);
      return res.data;
    },
    enabled: !!id,
  });

  const detail = query.data?.data;

  if (query.isLoading) {
    return <div className="flex items-center justify-center py-12"><p className="text-sm text-gray-500">Loading...</p></div>;
  }

  if (!detail) {
    return (
      <div className="space-y-4">
        <button onClick={() => navigate('/onboarding')} className="text-sm text-blue-600 hover:underline">Back to Templates</button>
        <p className="text-sm text-gray-500">Checklist not found.</p>
      </div>
    );
  }

  const categoryColors: Record<string, string> = {
    safety: 'bg-red-100 text-red-800',
    equipment: 'bg-purple-100 text-purple-800',
    protocols: 'bg-blue-100 text-blue-800',
    access: 'bg-green-100 text-green-800',
    admin: 'bg-gray-100 text-gray-800',
  };

  return (
    <div className="space-y-6">
      <button onClick={() => navigate('/onboarding')} className="text-sm text-blue-600 hover:underline">Back to Templates</button>

      <div>
        <h1 className="text-2xl font-bold text-gray-900">{detail.checklist.name}</h1>
        <p className="text-sm text-gray-500">Role: {detail.checklist.role.replace('_', ' ')} | {detail.items.length} items</p>
        {detail.checklist.description && (
          <div className="mt-1 text-sm text-gray-600">
            <MarkdownView value={detail.checklist.description} />
          </div>
        )}
      </div>

      <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="px-4 py-3 bg-gray-50 border-b border-gray-200">
          <h3 className="text-sm font-medium text-gray-900">Checklist Items</h3>
        </div>
        <ul className="divide-y divide-gray-200">
          {detail.items.length === 0 && (
            <li className="px-4 py-6 text-center text-sm text-gray-500">No items yet.</li>
          )}
          {detail.items.map((item, idx) => (
            <li key={item.id} className="px-4 py-3 flex items-start gap-3">
              <span className="mt-0.5 flex-shrink-0 w-6 h-6 rounded-full bg-gray-100 flex items-center justify-center text-xs font-medium text-gray-600">
                {idx + 1}
              </span>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium text-gray-900">{item.title}</span>
                  {item.required && (
                    <span className="text-xs text-red-600 font-medium">Required</span>
                  )}
                  <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${categoryColors[item.category] ?? 'bg-gray-100 text-gray-800'}`}>
                    {item.category}
                  </span>
                </div>
                {item.description && (
                  <div className="text-xs text-gray-500 mt-0.5">
                    <MarkdownView value={item.description} />
                  </div>
                )}
                {item.estimated_minutes > 0 && (
                  <p className="text-xs text-gray-400 mt-0.5">{item.estimated_minutes} min estimated</p>
                )}
              </div>
            </li>
          ))}
        </ul>
      </div>

      <BacklinksPanel type="checklist" id={id!} />
    </div>
  );
}
