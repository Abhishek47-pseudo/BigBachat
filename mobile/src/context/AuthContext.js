import React, { createContext, useContext, useEffect, useState } from 'react';
import {
  getMe,
  loginUser,
  logoutUser,
  registerUser,
  listHouseholds,
} from '../services/api';
import { clearTokens } from '../services/tokenStorage';

const AuthContext = createContext();

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [preferences, setPreferences] = useState(null);
  const [households, setHouseholds] = useState([]);
  const [activeHouseholdId, setActiveHouseholdId] = useState(null);
  const [isDemoMode, setIsDemoMode] = useState(false);
  const [loading, setLoading] = useState(true);

  const refreshProfile = async () => {
    try {
      const bundle = await getMe();
      setUser(bundle.user);
      setPreferences(bundle.preferences || null);
      const hhRes = await listHouseholds().catch(() => ({ households: bundle.households || [] }));
      const hhList = hhRes.households || bundle.households || [];
      setHouseholds(hhList);
      if (hhList.length > 0) {
        setActiveHouseholdId(prev =>
          hhList.some(h => h.id === prev) ? prev : hhList[0].id
        );
      } else {
        setActiveHouseholdId(null);
      }
      setIsDemoMode(false);
      return bundle;
    } catch (_err) {
      setUser(null);
      setPreferences(null);
      setHouseholds([]);
      setActiveHouseholdId(null);
      return null;
    }
  };

  useEffect(() => {
    (async () => {
      await refreshProfile();
      setLoading(false);
    })();
  }, []);

  const login = async (email, password) => {
    const res = await loginUser({ email, password });
    await refreshProfile();
    return res;
  };

  const register = async (fullName, email, password) => {
    return await registerUser({ fullName, email, password });
  };

  const logout = async () => {
    try {
      await logoutUser();
    } finally {
      await clearTokens();
      setUser(null);
      setPreferences(null);
      setHouseholds([]);
      setActiveHouseholdId(null);
      setIsDemoMode(false);
    }
  };

  const enterDemoMode = () => {
    setUser(null);
    setHouseholds([]);
    setActiveHouseholdId(null);
    setIsDemoMode(true);
  };

  const exitDemoMode = () => {
    setIsDemoMode(false);
  };

  const activeHousehold =
    households.find(h => h.id === activeHouseholdId) || households[0] || null;
  const activeMeterId =
    activeHousehold?.meters?.[0]?.id ||
    activeHousehold?.connections?.find(c => c.meter_id)?.meter_id ||
    (isDemoMode ? 'MTR-001' : null);

  return (
    <AuthContext.Provider
      value={{
        user,
        preferences,
        households,
        activeHousehold,
        activeHouseholdId: activeHousehold?.id || null,
        activeMeterId,
        setActiveHouseholdId,
        isAuthenticated: !!user,
        isDemoMode,
        loading,
        login,
        register,
        logout,
        refreshProfile,
        enterDemoMode,
        exitDemoMode,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
