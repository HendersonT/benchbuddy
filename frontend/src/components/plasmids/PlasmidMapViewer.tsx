import { useState, useEffect, lazy, Suspense, Component, type ReactNode } from 'react';
import { useQuery } from '@tanstack/react-query';
import api from '../../api/client';

// Lazy-load seqviz to keep initial bundle small
const SeqViz = lazy(() => import('seqviz').then(mod => ({ default: mod.SeqViz })));

// Error boundary for safety
class ViewerErrorBoundary extends Component<
  { children: ReactNode },
  { hasError: boolean; error: string }
> {
  constructor(props: { children: ReactNode }) {
    super(props);
    this.state = { hasError: false, error: '' };
  }

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, error: error.message };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-800">
            Plasmid map viewer encountered an error.
          </p>
          <p className="mt-1 text-xs text-amber-600">{this.state.error}</p>
          <button
            onClick={() => this.setState({ hasError: false, error: '' })}
            className="mt-2 text-xs font-medium text-blue-600 hover:text-blue-800"
          >
            Try again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

interface ParsedFeature {
  name: string;
  start: number;
  end: number;
  type: string;
  direction: number; // 1 = forward, -1 = reverse
  color?: string;
}

// Feature type → color mapping
const FEATURE_COLORS: Record<string, string> = {
  CDS: '#4CAF50',
  promoter: '#FF9800',
  terminator: '#F44336',
  rep_origin: '#2196F3',
  misc_feature: '#9C27B0',
  primer_bind: '#00BCD4',
  LTR: '#795548',
  gene: '#8BC34A',
  regulatory: '#FF5722',
};

function parseGenBankToSeqViz(content: string): {
  name: string;
  seq: string;
  annotations: ParsedFeature[];
} | null {
  // Simple GenBank parser for seqviz format
  const lines = content.split('\n');
  let name = 'Untitled';
  let seq = '';
  let inOrigin = false;
  const annotations: ParsedFeature[] = [];

  // Parse LOCUS for name
  const locusLine = lines.find(l => l.startsWith('LOCUS'));
  if (locusLine) {
    const parts = locusLine.trim().split(/\s+/);
    if (parts.length >= 2) name = parts[1];
  }

  // Parse FEATURES section
  let inFeatures = false;
  let currentFeature: { type: string; location: string; qualifiers: Record<string, string> } | null = null;
  let lastQualifier = '';

  for (const line of lines) {
    if (line.startsWith('FEATURES')) {
      inFeatures = true;
      continue;
    }
    if (line.startsWith('ORIGIN')) {
      // Flush last feature
      if (currentFeature) flushFeature(currentFeature, annotations);
      inFeatures = false;
      inOrigin = true;
      continue;
    }
    if (line.startsWith('//')) {
      inOrigin = false;
      continue;
    }

    if (inFeatures) {
      // Feature key line: starts at column 5 with a non-space
      if (line.length > 5 && line[5] !== ' ' && line.substring(0, 5).trim() === '') {
        if (currentFeature) flushFeature(currentFeature, annotations);
        const match = line.trim().match(/^(\S+)\s+(complement\()?(\d+)\.\.(\d+)\)?/);
        if (match) {
          currentFeature = {
            type: match[1],
            location: line.trim().substring(match[1].length).trim(),
            qualifiers: {},
          };
        } else {
          currentFeature = null;
        }
      } else if (currentFeature && line.includes('/')) {
        // Qualifier line
        const qMatch = line.trim().match(/^\/(\w+)="?([^"]*)"?$/);
        if (qMatch) {
          lastQualifier = qMatch[1];
          currentFeature.qualifiers[lastQualifier] = qMatch[2];
        }
      }
    }

    if (inOrigin) {
      // Sequence lines: numbers followed by bases
      const seqMatch = line.match(/^\s*\d+\s+([a-zA-Z\s]+)$/);
      if (seqMatch) {
        seq += seqMatch[1].replace(/\s/g, '');
      }
    }
  }

  if (!seq) return null;

  return { name, seq, annotations };
}

function flushFeature(
  feat: { type: string; location: string; qualifiers: Record<string, string> },
  annotations: ParsedFeature[],
) {
  const locMatch = feat.location.match(/(complement\()?(\d+)\.\.(\d+)/);
  if (!locMatch) return;

  const isComplement = !!locMatch[1];
  const start = parseInt(locMatch[2], 10) - 1; // 0-indexed for seqviz
  const end = parseInt(locMatch[3], 10);

  const name = feat.qualifiers.label || feat.qualifiers.gene || feat.qualifiers.product || feat.qualifiers.note || feat.type;

  annotations.push({
    name,
    start,
    end,
    type: feat.type,
    direction: isComplement ? -1 : 1,
    color: FEATURE_COLORS[feat.type] || '#78909C',
  });
}

export default function PlasmidMapViewer({
  plasmidId,
  hasGenBank,
}: {
  plasmidId: string;
  hasGenBank: boolean;
}) {
  const [parsedData, setParsedData] = useState<{
    name: string;
    seq: string;
    annotations: ParsedFeature[];
  } | null>(null);
  const [parseError, setParseError] = useState<string | null>(null);

  const genbankQuery = useQuery({
    queryKey: ['plasmid-genbank', plasmidId],
    queryFn: async () => {
      const res = await api.get<string>(`/plasmids/${plasmidId}/genbank`, {
        transformResponse: [(data: string) => data],
      });
      return res.data;
    },
    enabled: hasGenBank,
  });

  useEffect(() => {
    if (genbankQuery.data) {
      try {
        const result = parseGenBankToSeqViz(genbankQuery.data);
        if (result) {
          setParsedData(result);
        } else {
          setParseError('Could not parse GenBank file.');
        }
      } catch (err) {
        setParseError(String(err));
      }
    }
  }, [genbankQuery.data]);

  if (!hasGenBank) {
    return (
      <div className="rounded-lg border border-dashed border-gray-300 bg-white p-8 text-center shadow-sm">
        <p className="text-sm text-gray-400">No GenBank file uploaded.</p>
        <p className="mt-1 text-xs text-gray-300">Upload a .gb file to enable the plasmid map viewer.</p>
      </div>
    );
  }

  if (genbankQuery.isLoading) {
    return (
      <div className="rounded-lg border border-gray-200 bg-white p-8 text-center text-sm text-gray-400 shadow-sm">
        Loading sequence data...
      </div>
    );
  }

  if (genbankQuery.error || parseError) {
    return (
      <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
        <p className="text-sm font-medium text-amber-800">Unable to load or parse GenBank file.</p>
        {parseError && <p className="mt-1 text-xs text-amber-600">{parseError}</p>}
      </div>
    );
  }

  if (!parsedData) {
    return (
      <div className="rounded-lg border border-gray-200 bg-white p-8 text-center text-sm text-gray-400 shadow-sm">
        No sequence data available.
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-gray-200 bg-white shadow-sm overflow-hidden">
      <ViewerErrorBoundary>
        <Suspense
          fallback={
            <div className="py-8 text-center text-sm text-gray-400">
              Loading plasmid viewer...
            </div>
          }
        >
          <SeqViz
            name={parsedData.name}
            seq={parsedData.seq}
            annotations={parsedData.annotations}
            viewer="circular"
            style={{ height: 500, width: '100%' }}
          />
        </Suspense>
      </ViewerErrorBoundary>
    </div>
  );
}
