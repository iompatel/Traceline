"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { RoleName, User } from "@/types";

interface AuthContextType {
  user: User | null;
  isLoading: boolean;
  sessionError: string | null;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  hasRole: (role: RoleName) => boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [sessionError, setSessionError] = useState<string | null>(null);

  useEffect(() => {
    async function checkSession() {
      try {
        const session = await api.getMe();
        setUser(session.user);
        setSessionError(null);
      } catch (error) {
        setUser(null);
        if (!(error instanceof ApiError) || error.status !== 401) {
          setSessionError(error instanceof Error ? error.message : "Authentication service unavailable.");
        }
      } finally {
        setIsLoading(false);
      }
    }
    checkSession();
  }, []);

  // Live avatar updates from the settings page
  useEffect(() => {
    const handler = (e: Event) => {
      const detail = (e as CustomEvent).detail as string | null;
      setUser((u) => (u ? { ...u, avatar: detail } : u));
    };
    window.addEventListener("traceline:avatar-updated", handler);
    return () => window.removeEventListener("traceline:avatar-updated", handler);
  }, []);

  const login = async (email: string, password: string) => {
    setIsLoading(true);
    setSessionError(null);
    try {
      const loggedUser = await api.login(email, password);
      setUser(loggedUser);
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async () => {
    try {
      await api.logout();
    } finally {
      setUser(null);
    }
  };

  const hasRole = (role: RoleName) => {
    return user?.roles.includes(role) ?? false;
  };

  return (
    <AuthContext.Provider value={{ user, isLoading, sessionError, login, logout, hasRole }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
