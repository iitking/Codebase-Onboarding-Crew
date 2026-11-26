"use client";

import { useEffect, useState } from "react";
import { getMe, getToken, setToken as saveToken, clearToken } from "./api";

export interface User {
  id: string;
  username: string;
  email: string;
  created_at: number;
  github_token_configured: boolean;
  preferred_level: string;
}

export function useAuth() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setLoading(false);
      return;
    }
    getMe()
      .then((userData) => {
        setUser(userData);
      })
      .catch(() => {
        clearToken();
        setUser(null);
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  const login = (token: string, userData: User) => {
    saveToken(token);
    setUser(userData);
  };

  const logout = () => {
    clearToken();
    setUser(null);
  };

  return { user, loading, login, logout, isAuthenticated: !!user };
}
