import React, { createContext, useContext, useEffect, useState } from 'react';
import { api } from '../api/client';
import { useAuth } from './AuthContext';

const EcologicalDataContext = createContext(null);

export function EcologicalDataProvider({ children }) {
  const { authenticated, loading: authLoading } = useAuth();
  const [overview, setOverview] = useState(null);
  const [coefficients, setCoefficients] = useState(null);
  const [rankingData, setRankingData] = useState(null);
  const [budget, setBudget] = useState(40);
  const [regionFilter, setRegionFilter] = useState('ALL');
  const [loadingOverview, setLoadingOverview] = useState(true);
  const [loadingRank, setLoadingRank] = useState(false);
  const [selectedSiteId, setSelectedSiteId] = useState(null);
  const [apiError, setApiError] = useState(null);
  const [reducedMotion, setReducedMotion] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    setReducedMotion(mq.matches);
    const onChange = (e) => setReducedMotion(e.matches);
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, []);

  useEffect(() => {
    if (authLoading) return undefined;
    if (!authenticated) {
      setOverview(null);
      setCoefficients(null);
      setRankingData(null);
      setSelectedSiteId(null);
      setApiError(null);
      setLoadingOverview(false);
      setLoadingRank(false);
      return undefined;
    }
    let cancelled = false;
    setLoadingOverview(true);
    Promise.all([api.getOverview(), api.getCoefficients()])
      .then(([ov, coef]) => {
        if (!cancelled) {
          setOverview(ov);
          setCoefficients(coef);
          setLoadingOverview(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setApiError(err.message);
          setLoadingOverview(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [authLoading, authenticated]);

  useEffect(() => {
    if (authLoading || !authenticated) return undefined;
    let cancelled = false;
    setLoadingRank(true);
    api
      .getRanking(budget, regionFilter)
      .then((res) => {
        if (!cancelled) {
          setRankingData(res);
          setLoadingRank(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setApiError(err.message);
          setLoadingRank(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [authLoading, authenticated, budget, regionFilter]);

  const value = {
    overview,
    coefficients,
    rankingData,
    budget,
    setBudget,
    regionFilter,
    setRegionFilter,
    loadingOverview,
    loadingRank,
    selectedSiteId,
    setSelectedSiteId,
    apiError,
    reducedMotion,
  };

  return (
    <EcologicalDataContext.Provider value={value}>
      {children}
    </EcologicalDataContext.Provider>
  );
}

export function useEcologicalData() {
  const ctx = useContext(EcologicalDataContext);
  if (!ctx) {
    throw new Error('useEcologicalData must be used inside EcologicalDataProvider');
  }
  return ctx;
}
