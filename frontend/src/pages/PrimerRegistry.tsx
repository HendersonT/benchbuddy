import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../api/client';
import type { Primer, ApiResponse } from '../api/client';
import PrimerForm from '../components/plasmids/PrimerForm';

export default function PrimerRegistry() {
  const [primers, setPrimers] = useState<Primer[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showAddForm, setShowAddForm] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    const timeout = setTimeout(() => {
      fetchPrimers();
    }, 300);
    return () => clearTimeout(timeout);
  }, [search]);

  async function fetchPrimers() {
    setLoading(true);
    setError('');
    try {
      const params: Record<string, string> = { limit: '200' };
      if (search) params.search = search;
      const res = await api.get<ApiResponse<Primer[]>>('/primers', { params });
      setPrimers(res.data.data);
    } catch {
      setError('Failed to load primers');
    } finally {
      setLoading(false);
    }
  }

  function truncateSeq(seq: string, max = 40): string {
    if (!seq) return '\u2014';
    return seq.length > max ? seq.slice(0, max) + '\u2026' : seq;
  }

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-gray-800">Primer Registry</h1>
        <button
          onClick={() => setShowAddForm(true)}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          + Add Primer
        </button>
      </div>

      <div className="mb-4">
        <input
          type="text"
          placeholder="Search by name or sequence\u2026"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full max-w-md px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
        />
      </div>

      {error && (
        <div className="mb-4 p-3 bg-red-50 text-red-700 rounded-lg">{error}</div>
      )}

      {loading ? (
        <div className="flex justify-center py-12">
          <svg className="h-8 w-8 animate-spin text-blue-600" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
          </svg>
        </div>
      ) : primers.length === 0 ? (
        <div className="text-center py-12 text-gray-500">
          {search ? 'No primers match your search.' : 'No primers registered yet.'}
        </div>
      ) : (
        <div className="bg-white rounded-lg border border-gray-200 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Name</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Sequence</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Tm (°C)</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Direction</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Purpose</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Description</th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {primers.map((primer) => (
                  <tr
                    key={primer.id}
                    className="hover:bg-gray-50 cursor-pointer"
                    onClick={() => navigate(`/primers/${primer.id}`)}
                  >
                    <td className="px-4 py-3 text-sm font-medium text-gray-900 whitespace-nowrap">
                      {primer.name}
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-600 font-mono">
                      {truncateSeq(primer.sequence)}
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-600 whitespace-nowrap">
                      {primer.melting_temp != null ? primer.melting_temp.toFixed(1) : '\u2014'}
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-600 whitespace-nowrap">
                      {primer.direction || '\u2014'}
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-600 whitespace-nowrap">
                      {primer.purpose || '\u2014'}
                    </td>
                    <td className="px-4 py-3 text-sm text-gray-500 max-w-xs truncate">
                      {primer.description || '\u2014'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="px-4 py-3 bg-gray-50 text-sm text-gray-500">
            {primers.length} primer{primers.length !== 1 ? 's' : ''}
          </div>
        </div>
      )}

      {showAddForm && (
        <PrimerForm
          onClose={() => setShowAddForm(false)}
          onSuccess={(newPrimer) => {
            setShowAddForm(false);
            fetchPrimers();
            navigate(`/primers/${newPrimer.id}`);
          }}
        />
      )}
    </div>
  );
}
