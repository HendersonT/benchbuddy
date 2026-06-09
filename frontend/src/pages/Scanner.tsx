import { useEffect, useRef, useState, useCallback, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../api/client';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

interface ResolvedItem {
  type: string;
  id: string;
  label?: string;
}

type ScannerStatus = 'idle' | 'scanning' | 'resolving' | 'resolved' | 'not_found' | 'error';

// ---------------------------------------------------------------------------
// Route mapping — maps resolved item types to frontend routes
// ---------------------------------------------------------------------------

function routeForItem(item: ResolvedItem): string {
  switch (item.type) {
    case 'part':
      return `/inventory/${item.id}`;
    case 'stock':
      // Stock items navigate to their parent part page
      return `/inventory/${item.id}`;
    case 'equipment':
      return `/equipment/${item.id}`;
    case 'location':
      return `/freezer-map`;
    default:
      return `/inventory/${item.id}`;
  }
}

// ---------------------------------------------------------------------------
// Scanner page
// ---------------------------------------------------------------------------

export default function Scanner() {
  const navigate = useNavigate();
  const scannerRef = useRef<HTMLDivElement>(null);
  const scannerInstanceRef = useRef<unknown>(null);

  const [status, setStatus] = useState<ScannerStatus>('idle');
  const [scannedValue, setScannedValue] = useState('');
  const [resolvedItem, setResolvedItem] = useState<ResolvedItem | null>(null);
  const [errorMessage, setErrorMessage] = useState('');
  const [manualInput, setManualInput] = useState('');
  const [cameraStarted, setCameraStarted] = useState(false);

  // -----------------------------------------------------------------------
  // Resolve a scanned/entered barcode value
  // -----------------------------------------------------------------------

  const resolveBarcode = useCallback(
    async (value: string) => {
      const trimmed = value.trim();
      if (!trimmed) return;

      setScannedValue(trimmed);
      setStatus('resolving');
      setResolvedItem(null);
      setErrorMessage('');

      try {
        const res = await api.post<{ data: ResolvedItem }>('/barcode/resolve', {
          data: trimmed,
        });
        const item = res.data.data;
        setResolvedItem(item);
        setStatus('resolved');
      } catch (err: unknown) {
        const axiosErr = err as { response?: { status?: number } };
        if (axiosErr.response?.status === 404 || axiosErr.response?.status === 422) {
          setStatus('not_found');
          setErrorMessage(`No item found for barcode: ${trimmed}`);
        } else {
          setStatus('error');
          setErrorMessage('Failed to resolve barcode. Please try again.');
        }
      }
    },
    [],
  );

  // -----------------------------------------------------------------------
  // Initialize camera scanner
  // -----------------------------------------------------------------------

  const startScanner = useCallback(async () => {
    if (scannerInstanceRef.current || !scannerRef.current) return;

    try {
      // Dynamic import to avoid SSR issues and keep the bundle smaller
      const { Html5QrcodeScanner } = await import('html5-qrcode');

      const scanner = new Html5QrcodeScanner(
        'scanner-region',
        {
          fps: 10,
          qrbox: { width: 250, height: 250 },
          rememberLastUsedCamera: true,
          showTorchButtonIfSupported: true,
        },
        /* verbose= */ false,
      );

      scanner.render(
        // onScanSuccess
        (decodedText: string) => {
          // Stop scanning once we have a result
          scanner.clear().catch(() => {});
          scannerInstanceRef.current = null;
          setCameraStarted(false);
          resolveBarcode(decodedText);
        },
        // onScanFailure — ignore, these fire constantly when no code is visible
        () => {},
      );

      scannerInstanceRef.current = scanner;
      setCameraStarted(true);
      setStatus('scanning');
    } catch {
      setStatus('error');
      setErrorMessage(
        'Unable to start camera. Please check browser permissions or use the manual entry below.',
      );
    }
  }, [resolveBarcode]);

  // -----------------------------------------------------------------------
  // Cleanup on unmount
  // -----------------------------------------------------------------------

  useEffect(() => {
    return () => {
      if (scannerInstanceRef.current) {
        const s = scannerInstanceRef.current as { clear: () => Promise<void> };
        s.clear().catch(() => {});
        scannerInstanceRef.current = null;
      }
    };
  }, []);

  // -----------------------------------------------------------------------
  // Manual entry submission
  // -----------------------------------------------------------------------

  function handleManualSubmit(e: FormEvent) {
    e.preventDefault();
    resolveBarcode(manualInput);
  }

  // -----------------------------------------------------------------------
  // Navigate to the resolved item
  // -----------------------------------------------------------------------

  function handleNavigateToItem() {
    if (resolvedItem) {
      navigate(routeForItem(resolvedItem));
    }
  }

  // -----------------------------------------------------------------------
  // Reset to scan again
  // -----------------------------------------------------------------------

  function handleScanAgain() {
    setStatus('idle');
    setScannedValue('');
    setResolvedItem(null);
    setErrorMessage('');
    setManualInput('');
  }

  // -----------------------------------------------------------------------
  // Render
  // -----------------------------------------------------------------------

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Barcode Scanner</h1>
        <p className="text-sm text-gray-500">
          Scan a QR code or barcode to look up items in the system
        </p>
      </div>

      {/* Scanner area */}
      <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="border-b border-gray-200 px-5 py-4">
          <h2 className="text-lg font-semibold text-gray-900">Camera Scanner</h2>
          <p className="text-sm text-gray-500">
            Point your camera at a QR code or barcode
          </p>
        </div>
        <div className="p-5">
          {!cameraStarted && status !== 'resolving' && status !== 'resolved' && status !== 'not_found' ? (
            <div className="flex flex-col items-center gap-4 py-8">
              <div className="flex h-20 w-20 items-center justify-center rounded-full bg-blue-50">
                <svg
                  className="h-10 w-10 text-blue-600"
                  xmlns="http://www.w3.org/2000/svg"
                  fill="none"
                  viewBox="0 0 24 24"
                  strokeWidth={1.5}
                  stroke="currentColor"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    d="M6.827 6.175A2.31 2.31 0 015.186 7.23c-.38.054-.757.112-1.134.175C2.999 7.58 2.25 8.507 2.25 9.574V18a2.25 2.25 0 002.25 2.25h15A2.25 2.25 0 0021.75 18V9.574c0-1.067-.75-1.994-1.802-2.169a47.865 47.865 0 00-1.134-.175 2.31 2.31 0 01-1.64-1.055l-.822-1.316a2.192 2.192 0 00-1.736-1.039 48.774 48.774 0 00-5.232 0 2.192 2.192 0 00-1.736 1.039l-.821 1.316z"
                  />
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    d="M16.5 12.75a4.5 4.5 0 11-9 0 4.5 4.5 0 019 0zM18.75 10.5h.008v.008h-.008V10.5z"
                  />
                </svg>
              </div>
              <button
                onClick={startScanner}
                className="rounded-lg bg-blue-600 px-6 py-3 text-sm font-medium text-white hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none"
              >
                Start Camera
              </button>
              <p className="text-xs text-gray-400">
                Your browser will ask for camera permission
              </p>
            </div>
          ) : null}

          {/* html5-qrcode mounts its UI here */}
          <div
            id="scanner-region"
            ref={scannerRef}
            className={cameraStarted ? '' : 'hidden'}
          />
        </div>
      </div>

      {/* Status / Result panel */}
      {status === 'resolving' && (
        <div className="rounded-lg border border-blue-200 bg-blue-50 p-5">
          <div className="flex items-center gap-3">
            <svg
              className="h-5 w-5 animate-spin text-blue-600"
              xmlns="http://www.w3.org/2000/svg"
              fill="none"
              viewBox="0 0 24 24"
            >
              <circle
                className="opacity-25"
                cx="12"
                cy="12"
                r="10"
                stroke="currentColor"
                strokeWidth="4"
              />
              <path
                className="opacity-75"
                fill="currentColor"
                d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
              />
            </svg>
            <div>
              <p className="text-sm font-medium text-blue-800">Resolving barcode...</p>
              <p className="text-xs text-blue-600">{scannedValue}</p>
            </div>
          </div>
        </div>
      )}

      {status === 'resolved' && resolvedItem && (
        <div className="rounded-lg border border-green-200 bg-green-50 p-5">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-green-800">Item found!</p>
              <p className="text-xs text-green-600">
                Type: <span className="font-medium">{resolvedItem.type}</span>
                {resolvedItem.label && (
                  <> &middot; {resolvedItem.label}</>
                )}
              </p>
              <p className="mt-1 text-xs text-green-500">Scanned: {scannedValue}</p>
            </div>
            <div className="flex gap-2">
              <button
                onClick={handleNavigateToItem}
                className="rounded-lg bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700 focus:ring-2 focus:ring-green-500 focus:ring-offset-2 focus:outline-none"
              >
                View Item
              </button>
              <button
                onClick={handleScanAgain}
                className="rounded-lg border border-green-300 bg-white px-4 py-2 text-sm font-medium text-green-700 hover:bg-green-50 focus:ring-2 focus:ring-green-500 focus:ring-offset-2 focus:outline-none"
              >
                Scan Again
              </button>
            </div>
          </div>
        </div>
      )}

      {status === 'not_found' && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-5">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-amber-800">Item not found</p>
              <p className="text-xs text-amber-600">{errorMessage}</p>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() =>
                  navigate(`/inventory?search=${encodeURIComponent(scannedValue)}`)
                }
                className="rounded-lg border border-amber-300 bg-white px-4 py-2 text-sm font-medium text-amber-700 hover:bg-amber-50 focus:ring-2 focus:ring-amber-500 focus:ring-offset-2 focus:outline-none"
              >
                Search Inventory
              </button>
              <button
                onClick={handleScanAgain}
                className="rounded-lg border border-amber-300 bg-white px-4 py-2 text-sm font-medium text-amber-700 hover:bg-amber-50 focus:ring-2 focus:ring-amber-500 focus:ring-offset-2 focus:outline-none"
              >
                Scan Again
              </button>
            </div>
          </div>
        </div>
      )}

      {status === 'error' && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-5">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-red-800">Error</p>
              <p className="text-xs text-red-600">{errorMessage}</p>
            </div>
            <button
              onClick={handleScanAgain}
              className="rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-medium text-red-700 hover:bg-red-50 focus:ring-2 focus:ring-red-500 focus:ring-offset-2 focus:outline-none"
            >
              Try Again
            </button>
          </div>
        </div>
      )}

      {/* Manual entry */}
      <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="border-b border-gray-200 px-5 py-4">
          <h2 className="text-lg font-semibold text-gray-900">Manual Entry</h2>
          <p className="text-sm text-gray-500">
            Type or paste a barcode value to look it up
          </p>
        </div>
        <div className="p-5">
          <form onSubmit={handleManualSubmit} className="flex gap-3">
            <input
              type="text"
              placeholder="e.g. BB:part:abc123-..."
              value={manualInput}
              onChange={(e) => setManualInput(e.target.value)}
              className="flex-1 rounded-lg border border-gray-300 px-4 py-2 text-sm focus:border-blue-500 focus:ring-1 focus:ring-blue-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={!manualInput.trim()}
              className="rounded-lg bg-blue-600 px-5 py-2 text-sm font-medium text-white hover:bg-blue-700 focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 focus:outline-none disabled:cursor-not-allowed disabled:opacity-50"
            >
              Look Up
            </button>
          </form>
        </div>
      </div>

      {/* Help / Info */}
      <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="border-b border-gray-200 px-5 py-4">
          <h2 className="text-lg font-semibold text-gray-900">Supported Formats</h2>
        </div>
        <div className="p-5">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <h3 className="text-sm font-medium text-gray-900">BenchBuddy QR Codes</h3>
              <p className="mt-1 text-xs text-gray-500">
                Format: BB:type:uuid (e.g., BB:part:abc123, BB:stock:def456,
                BB:equipment:ghi789, BB:location:jkl012)
              </p>
            </div>
            <div>
              <h3 className="text-sm font-medium text-gray-900">Commercial Barcodes</h3>
              <p className="mt-1 text-xs text-gray-500">
                UPC/EAN barcodes are matched against supplier part SKUs in the
                inventory database. If no match is found, you can search manually.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
