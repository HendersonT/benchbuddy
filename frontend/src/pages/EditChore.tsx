import { useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import api from '../api/client';
import type { ApiResponse, Chore } from '../api/client';
import ChoreForm from '../components/operations/ChoreForm';

export default function EditChore() {
  const { id } = useParams<{ id: string }>();

  const choreQuery = useQuery({
    queryKey: ['chore', id],
    queryFn: async () => {
      const res = await api.get<ApiResponse<Chore>>(`/chores/${id}`);
      return res.data.data;
    },
    enabled: !!id,
  });

  if (choreQuery.isLoading) {
    return <div className="py-12 text-center text-sm text-gray-400">Loading...</div>;
  }

  if (choreQuery.error || !choreQuery.data) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-4">
        <p className="text-sm font-medium text-red-800">Chore not found.</p>
      </div>
    );
  }

  const chore = choreQuery.data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Edit Chore</h1>
        <p className="text-sm text-gray-500">{chore.name}</p>
      </div>
      <ChoreForm initialValues={chore} />
    </div>
  );
}
