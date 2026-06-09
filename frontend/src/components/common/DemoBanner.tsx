import { useEffect, useState } from 'react';
import client from '../../api/client';

// Renders a fixed top banner ONLY when the backend reports demo_mode.
// Production returns demo_mode=false → component renders nothing.
export default function DemoBanner() {
  const [demo, setDemo] = useState(false);

  useEffect(() => {
    let alive = true;
    client
      .get('/health')
      .then((r) => {
        if (alive) setDemo(Boolean(r.data?.demo_mode));
      })
      .catch(() => {
        /* health unreachable → assume not demo */
      });
    return () => {
      alive = false;
    };
  }, []);

  if (!demo) return null;

  return (
    <div className="w-full bg-amber-500 px-4 py-1 text-center text-sm font-semibold text-amber-950">
      DEMO — synthetic data only, resets nightly. Log in with{' '}
      <code className="rounded bg-amber-200 px-1">demo@demo.lab</code> /{' '}
      <code className="rounded bg-amber-200 px-1">demo</code>
    </div>
  );
}
