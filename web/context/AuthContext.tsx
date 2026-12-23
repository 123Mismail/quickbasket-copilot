"use client";

import { createContext, useContext, useState, ReactNode } from "react";

interface AuthState {
  token:      string | null;
  customerId: string | null;
  name:       string | null;
}

interface AuthContextValue extends AuthState {
  setAuth: (token: string, customerId: string, name: string) => void;
  clearAuth: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [auth, setAuthState] = useState<AuthState>({
    token:      null,
    customerId: null,
    name:       null,
  });

  function setAuth(token: string, customerId: string, name: string) {
    setAuthState({ token, customerId, name });
  }

  function clearAuth() {
    setAuthState({ token: null, customerId: null, name: null });
  }

  return (
    <AuthContext.Provider value={{ ...auth, setAuth, clearAuth }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
