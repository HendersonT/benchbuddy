import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from 'react';
import api from '../api/client';

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface User {
  id: string;
  email: string;
  display_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

interface LoginResponseUser {
  id: string;
  email: string;
  name: string;
  role: string;
}

interface AuthContextValue {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

// ---------------------------------------------------------------------------
// Context
// ---------------------------------------------------------------------------

const AuthContext = createContext<AuthContextValue | null>(null);

// ---------------------------------------------------------------------------
// Provider
// ---------------------------------------------------------------------------

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // On mount: try /auth/me. If 200, user is logged in. The axios 401-refresh
  // interceptor transparently handles the "access expired but refresh valid"
  // case during this call. If still 401 after refresh, we're logged out.
  useEffect(() => {
    api
      .get<{ data: User }>('/auth/me')
      .then((res) => setUser(res.data.data))
      .catch(() => setUser(null))
      .finally(() => setIsLoading(false));
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const res = await api.post<{
      data: { user: LoginResponseUser; expires_in: number };
    }>('/auth/login', { email, password });

    // Login response gives us the user inline — no /auth/me round-trip needed.
    // Map the API's `name` field onto the frontend's `display_name`.
    const u = res.data.data.user;
    setUser({
      id: u.id,
      email: u.email,
      display_name: u.name,
      role: u.role,
      is_active: true,
      created_at: '',
    });
  }, []);

  const logout = useCallback(async () => {
    // Best-effort: clear server-side cookies. Ignore failure (we're logging out anyway).
    try {
      await api.post('/auth/logout');
    } catch {
      // ignore
    }
    setUser(null);
    window.location.href = '/login';
  }, []);

  return React.createElement(
    AuthContext.Provider,
    { value: { user, isAuthenticated: !!user, isLoading, login, logout } },
    children,
  );
}

// ---------------------------------------------------------------------------
// Hook
// ---------------------------------------------------------------------------

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>');
  return ctx;
}
